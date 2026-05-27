# Deep Research × Local Docker Sandbox 集成

> 在 [deep_research_compute_sandbox.md](deep_research_compute_sandbox.md) 描述的 E2B 沙盒架构之上,
> 新增一条**本地 Docker** 后端,作为 E2B 的零月费、可控替代。
> 设计原则:**与 E2B 后端完全平行,零代码改动到现有 E2B 实现**,通过指向新 yaml 启用。

---

## 1. 设计目标

让 compute-worker 在**不依赖 E2B 云服务**的前提下保留其全部能力:

- 容器级隔离的 Linux 沙盒
- 跨工具调用持久的 `sandbox_id` 句柄
- Python kernel 内存状态保留(对齐 E2B 的 IPython kernel 行为)
- Shell 命令、文件上传/下载、互联网下载
- 任务结束时自动提取 artifact + 清理容器(见 §3.2)

**适用场景:数据分析 + 生信** (镜像不预装符号数学/深度学习/金融数据栈,
按需在 [Dockerfile](../docker/sandbox/Dockerfile) 顶部扩展)。

### 与现有 E2B 路径的关系

| 文件 | 状态 |
|---|---|
| [config/agent_multi_deep_research_compute.yaml](../config/agent_multi_deep_research_compute.yaml) | **未修改** (E2B 后端) |
| [config/tool/tool-code-sandbox.yaml](../config/tool/tool-code-sandbox.yaml) | **未修改** (E2B MCP server) |
| [miroflow/tool/mcp_servers/code_sandbox.py](../miroflow/tool/mcp_servers/code_sandbox.py) | **未修改** (E2B 实现) |
| `config/agent_multi_deep_research_compute_docker.yaml` | **新增** (Docker 编排) |
| `config/tool/tool-code-sandbox-docker.yaml` | **新增** (Docker MCP server 注册) |
| `miroflow/tool/mcp_servers/code_sandbox_docker.py` | **新增** (Docker 实现) |
| `miroflow/utils/sandbox_cleanup.py` | **新增** (任务结束清理管线) |
| `docker/sandbox/Dockerfile` | **新增** (本地沙盒镜像) |
| `docker/sandbox/build.sh` | **新增** (一键 build) |
| `config/prompts/prompt_compute_worker.yaml` | **小改** (Formatting Conventions 段) |
| `config/prompts/prompt_outer_deep_research_compute.yaml` | **小改** (父任务收尾指示) |
| `scripts/run_single_task.py` | **小改** (preflight + 孤儿清扫 + pre_run_ids 快照 + finally cleanup) |
| `pyproject.toml` | **小改** (加 `[sandbox-docker]` optional deps) |

---

## 2. 接口契约(为什么只改了 prompt 的格式要求)

Docker 后端 MCP server 暴露的工具名称、参数签名、返回字符串格式与 E2B 后端**完全一致**:

| 工具 | 返回格式 |
|---|---|
| `create_sandbox(timeout)` | `"Sandbox created with sandbox_id: <id>"` |
| `run_command(command, sandbox_id)` | `"CommandResult(stderr=..., stdout=..., exit_code=..., error=...)"` |
| `run_python_code(code_block, sandbox_id)` | 同上 |
| `upload_file_from_local_to_sandbox(...)` | `"File uploaded to <path>"` |
| `download_file_from_internet_to_sandbox(...)` | `"File downloaded to <path>"` |
| `download_file_from_sandbox_to_local(...)` | `"File downloaded successfully to: <local path>"` |

`/home/user` 用户目录约定保留,`INVALID_SANDBOX_IDS` 黑名单保留。

Prompt 层面的两处小改(与沙盒接口无关,属于格式/流程规范):

- **`prompt_compute_worker.yaml`** — 新增 "Formatting Conventions" 段:禁用 `\[...\]`/`\(...\)` LaTeX 语法,强制 `$$...$$`(KaTeX/GitHub 兼容);artifact 占位符明确写明会被清理管线自动改写,worker 不加额外 markdown 包装。
- **`prompt_outer_deep_research_compute.yaml`** — Part B 步骤强调: worker 只管理自己的子项 (`0.0`, `0.1`, ...),顶层父项 (`0`) 必须由 main agent 在 worker 返回后 update→done;否则 plan.json 留有 stale `in_progress` 导致验证失败。

切换后端 = 换一份 agent yaml;prompt 主体逻辑不动。

---

## 3. 运行时架构

### 3.1 沙盒生命周期(MCP server 内部)

```
MCP server (Python 进程, FastMCP stdio)
  │
  ├─ 持久注册表  ./logs/sandboxes/registry.json
  │     sandbox_id → (container_name, host_port, kernel_id, expires_at)
  │
  ├─ 后台 reaper task (每 30s 扫一遍, 过期 docker rm)
  │     ⚠️  生命周期 = MCP server 进程;stdio 模式下父进程退出即被 cancel
  │
  └─ 每个 sandbox_id
        │
        └─ Docker 容器 (image: miroflow-sandbox:latest)
              │
              └─ jupyter kernelgateway (:8888 容器内 → 宿主随机端口)
                    │
                    └─ 1 个 long-lived python3 kernel  ← 变量状态在这
```

**Reaper 的局限**: MCP server 以 stdio 模式运行,main agent 退出时父进程关 stdin → MCP server
立即退出 → reaper asyncio task 被 cancel。因此**不能依赖 reaper 做任务结束清理**;
实际清理由 §3.2 的 post-task 管线承担。

### 3.2 任务生命周期:启动前 + finally 管线

`run_single_task.py` 把 sandbox 的完整生命周期分为**启动前**和**任务后**两段:

```
scripts/run_single_task.py
  │
  ├─ [启动前] _docker_preflight()                            ← R1 修复
  │       docker info       — daemon 可达?否则 exit(1)
  │       docker image inspect — 镜像存在?否则 exit(1)
  │
  ├─ [启动前] sweep_orphan_registrations(registry)           ← R8 修复 step-1
  │       对 registry 中每条记录做 docker inspect
  │       container NOT running → 从 registry 删除(并发安全:只删死的)
  │       stdout: [Sandbox sweep] removed N orphan(s): [...]
  │
  ├─ [启动前] 快照 pre_run_ids = set(registry.keys())        ← R8 修复 step-2
  │
  ├─ asyncio.run(_run_single_task(...))   ← 任务主体
  │
  └─ [finally] cleanup_task_sandboxes(pre_run_ids=pre_run_ids, ...)
        │
        ├─ 1. 收集本次 sandbox_id
        │       Registry 来源: 只取不在 pre_run_ids 里的条目 (本次新建的)
        │       plan.json 来源: notes 中的 sandbox_id=xxx (全取,归属本次)
        │
        ├─ 2. docker cp  /home/user/task_*/  →  <output_dir>/artifacts/task_*/
        │       仅对 _container_alive() 的容器执行;跳过已死容器
        │
        ├─ 3. 重写 report markdown 里的 artifact 引用
        │       [artifact:/home/user/task_X/foo.png]  →  ![foo.png](artifacts/task_X/foo.png)
        │       [artifact:/home/user/task_X/data.csv] →  [data.csv](artifacts/task_X/data.csv)
        │       反引号包裹形式先处理,避免留下裸 backtick
        │
        ├─ 4. docker rm -f  所有收集到的 sandbox
        │
        └─ 5. 从 registry.json 删除对应条目
```

关键约束:
- **顺序不可换**: artifact 必须在 `docker rm` 之前拷出;report 必须在 `save_task_report` 之后才能重写。
- **孤儿清扫在任务前**: 上次 crash 遗留的孤儿容器在本次任务启动前就被清掉,不影响本次 artifacts 收集。
- **并发安全**: `pre_run_ids` 快照确保 A 进程的 finally 只清 A 自己创建的 sandbox;B 进程的不受影响。

### 3.3 关键设计点

| 关节 | 实现 | 备注 |
|---|---|---|
| sandbox_id 生成 | `sbx_<uuid12>` | 同时作为容器名,方便 `docker ps` 调试 |
| 端口分配 | `-p 0:8888`,启动后 `inspect` 拿宿主端口 | 多 sandbox 并存不冲突 |
| Kernel 通信 | HTTP `POST /api/kernels` 建 kernel + WS `/api/kernels/<id>/channels` 跑 execute | 与 Jupyter Lab/Notebook 同协议 |
| 变量状态保持 | 同一 sandbox 全程共用 1 个 kernel | 对齐 E2B `sandbox.run_code()` |
| 文件 IO | `container.put_archive` / `get_archive` (tar 流) | 不依赖宿主 `docker cp` 子进程 |
| 互联网下载 | 容器内 `wget` (与 E2B 实现一致) | 网络模式 `bridge`,允许出站 |
| 超时续命 | 每次工具调用刷新 `expires_at = now + DEFAULT_TIMEOUT` | 与 E2B `set_timeout` 行为对齐 |
| 资源限额 | `mem_limit=2g`, `nano_cpus=2*10^9`, `pids_limit=512` | env var 可调 |
| 进程内并发 | kernel 单线程串行执行;同 sandbox 多 worker 调用 → 串行 | 对齐 E2B 行为 |
| Artifact 落盘 | finally → docker cp → artifacts/ | PNG 自动转 `![]()`;CSV/其他转 `[]()` |

### 3.4 启动恢复(MCP server 重启场景)

```
MCP server 启动
   │
   ├─ 读 ./logs/sandboxes/registry.json (上次落盘的句柄)
   │
   ├─ docker ps -a --filter label=miroflow.sandbox=1
   │     │
   │     ├─ 容器仍 running + gateway 可达 + 旧 kernel 仍存活 → 重建句柄注册
   │     ├─ 容器 running 但 kernel 丢了 → 新建 kernel,继承容器 (变量状态从此清零)
   │     └─ 容器已 stopped/dead → docker rm
   │
   └─ 启动 reaper 后台 task
```

**含义:** MCP server 崩溃/重启不会立即丢沙盒,但 kernel 内存状态会在"容器还在 / kernel 没了"
的子场景里清空。这与"容器是物理边界,kernel 是逻辑边界"的解耦一致。

---

## 4. 使用方式

### 4.1 一次性准备(只做一次)

#### a) 安装 optional 依赖

项目使用 [uv](https://docs.astral.sh/uv/) 管理,在 `pyproject.toml` 已注册
`[sandbox-docker]` extras,只需要 sync:

```bash
uv sync --extra sandbox-docker
```

装上 `docker / websockets / httpx` 并更新 `uv.lock`。默认依赖不受影响,
E2B 路径仍可继续用。

> 如果你长期跑 Docker 后端,可以把它写进默认 sync:
> ```bash
> uv sync --extra sandbox-docker --extra dev   # 一并装上开发工具
> ```
> 或在 CI 里指定 `UV_EXTRA=sandbox-docker`。

#### b) Build 沙盒镜像
```bash
./docker/sandbox/build.sh
# 或:
docker build -t miroflow-sandbox:latest docker/sandbox
```

首次 build 5-8 分钟,体积约 1.0-1.2GB。
包清单见 [Dockerfile](../docker/sandbox/Dockerfile),覆盖:

- 数据分析:numpy / pandas / pyarrow / scipy / statsmodels / scikit-learn / matplotlib / seaborn / plotly / networkx / tabulate / openpyxl
- 网络 IO:requests / httpx / beautifulsoup4 / lxml
- 生信:biopython / pyfaidx / pysam / pybedtools / gseapy (+ bedtools 二进制)

需要增删包,直接改 Dockerfile 重 build。

#### c) 验证 Docker daemon
```bash
docker info     # 确认 Desktop / WSL2 daemon 在跑
```

> **自动检测**: 使用 Docker 配置跑题时,`run_single_task.py` 会在任务启动前自动执行
> `docker info` 和 `docker image inspect` — daemon 未起或镜像未 build 时立即报错退出,
> 不需要再手动检查。

### 4.2 跑题

```bash
uv run python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute_docker.yaml \
  --output-dir logs/single_task_tests_docker \
  --task-question "你的研究问题"
```

E2B 版仍可继续用,不互相影响:
```bash
uv run python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute.yaml \
  --output-dir logs/single_task_tests \
  --task-question "你的研究问题"
```

任务结束时 stdout 会打印 cleanup 摘要:
```
[Sandbox cleanup] ids=['sbx_xxxx'] copied=2 dirs destroyed=['sbx_xxxx']
```

### 4.3 输出目录结构

```
logs/single_task_tests_docker/
└── single_task_<uuid>_<timestamp>/
    ├── plan.json                        # 任务计划 (顶层 task 0 = done)
    ├── report_<uuid>.md                 # 最终报告(artifact 引用已重写)
    ├── task_<uuid>_attempt_1_retry_0.json  # 完整轨迹
    ├── billing_<uuid>.txt               # 计费摘要(billing_enabled: true 时)
    └── artifacts/
        └── task_0/
            ├── data.csv                 # 沙盒内计算产物
            ├── result.png               # 图表(报告里用 ![]() 引用)
            └── ...
```

报告里的图可在任何支持 Markdown 的 viewer(VS Code、GitHub)直接预览。

### 4.4 资源/网络/超时调优

通过 env var 覆盖,无需改 yaml:

| env | 默认 | 含义 |
|---|---|---|
| `SANDBOX_IMAGE` | `miroflow-sandbox:latest` | Docker 镜像 tag |
| `SANDBOX_MEM_LIMIT` | `2g` | 内存上限 |
| `SANDBOX_CPU_COUNT` | `2` | CPU 核数(支持小数,如 `0.5`) |
| `SANDBOX_PIDS_LIMIT` | `512` | 进程数上限 |
| `SANDBOX_NETWORK` | `bridge` | `bridge` 允许出站,`none` 完全离线 |
| `SANDBOX_REGISTRY_DIR` | `./logs/sandboxes` | 句柄落盘目录 |
| `SANDBOX_BOOT_TIMEOUT` | `30` | 等 kernel gateway ready 的秒数 |
| `SANDBOX_REAPER_INTERVAL` | `30` | 后台回收扫描间隔 |
| `DEFAULT_TIMEOUT` | `600` | 沙盒空闲多少秒被 reaper 标为过期 |

### 4.5 手动清理(紧急情况)

```bash
# 清理所有 miroflow 沙盒容器(MCP 进程外)
docker ps -a --filter label=miroflow.sandbox=1 -q | xargs -r docker rm -f

# 重置注册表
echo '{}' > logs/sandboxes/registry.json
```

---

## 5. E2B / Docker 后端对照

| 维度 | E2B 后端 | Docker 后端 |
|---|---|---|
| 计费 | 按运行时长 | 免费(本地资源) |
| 启动延迟 | ~1-2s (远端调度) | ~3-5s (本地容器启动 + kernel ready) |
| 离线/合规 | ❌(数据出境) | ✅(本地) |
| 包定制 | E2B 模板 ID | 改 Dockerfile 重 build |
| 内存/CPU | 模板固定 | env var 可调 |
| 跨 worker 持久 | E2B sandbox_id | Docker container_name |
| Kernel 状态 | E2B IPython | 容器内 jupyter kernel |
| 网络出站 | 默认开 | 默认开(`SANDBOX_NETWORK=bridge`) |
| 自动回收 | E2B `set_timeout` | finally 块 cleanup (不依赖 reaper) |
| Artifact 落盘 | 需手动 download | finally 块自动 docker cp + 报告重写 |
| 调试 | E2B dashboard | `docker logs <sandbox_id>` |
| 前置依赖 | `E2B_API_KEY` | Docker Desktop / WSL2 daemon |

---

## 6. 已知风险

### R1 — Docker daemon 必须在跑 ✅ 已修复
`run_single_task.py` 在任务启动前执行 `_docker_preflight()`:

1. `docker info` 验证 daemon 可达 → 不可达时立即 `sys.exit(1)` 并给出平台专属提示。
2. `docker image inspect <SANDBOX_IMAGE>` 验证镜像存在 → 不存在时给出 `./docker/sandbox/build.sh` 提示。

只在 `--config-path` 包含 `docker` 字样时触发,非 Docker 跑题零开销。

### R2 — 镜像首次 pull/build 不在沙盒生命周期内 ✅ 已改善
`_docker_preflight()` 在任务启动前做 `docker image inspect`:镜像不存在时立即
`exit(1)` 并打印 `./docker/sandbox/build.sh` 提示,不再等到 `create_sandbox` 调用时才报错。
**剩余对策**:首次部署在 README / CI 的 setup 步骤里加 `./docker/sandbox/build.sh`。

### R3 — Windows / Docker Desktop 端口绑定行为
`-p 0:8888` 让 Docker 随机选宿主端口。Windows + Docker Desktop 下端口能用,
但**不能**用 `--network host`(Docker Desktop for Windows 不支持)。我们走的是默认 bridge + 端口映射,
不依赖 host network,所以兼容性 OK。

### R4 — Kernel 状态 vs 容器状态解耦
容器活着不等于 kernel 状态完整。MCP server 重启后 adopt 容器时,
**旧 kernel 是否在 gateway 中存活**需要 HTTP probe;若已 GC,我们建新 kernel,
**变量状态就清零了**。worker prompt 里"上一步 fit 的模型,下一步直接调用"
跨 MCP server 重启**不保证可达**。

**对策**:compute-worker 报告 Artifacts 段把中间产物 pickle 到 `/home/user/task_<id>/`,
依赖文件而非内存,自然耐重启。

### R5 — `bedtools` 等系统二进制依赖
Dockerfile 装了 `bedtools` 给 `pybedtools` 用,如果未来 worker 需要其他系统二进制
(samtools / bcftools / mafft / blast+),需要扩 Dockerfile 重 build。这是显式约束,不是缺陷。

### R6 — 大文件 IO 走 tar 流
`put_archive` / `get_archive` 把整个文件读到内存再传。超过几百 MB 的文件会撑内存。
**对策**:大文件用 `download_file_from_internet_to_sandbox` 在容器内 wget,不要本地→沙盒上传。

### R7 — Reaper 在 stdio 模式下失活(已知,已补救)
Reaper 是 asyncio task,生命周期 = MCP server 进程。stdio 模式下父进程退出即 cancel reaper。
**已补救**: §3.2 的 finally 块 cleanup 完全不依赖 reaper;任务结束即触发,不等超时。
Reaper 仍保留作运行中的安全网(长任务期间 idle sandbox 回收),但不再是唯一回收路径。

### R8 — finally cleanup 在并发场景下会误删 ✅ 已修复
双重保护:

**1. 任务启动前 — 孤儿清扫(`sweep_orphan_registrations`)**
在 `asyncio.run()` 之前调用:`docker inspect` 确认每个 registry 条目的容器是否仍在运行,
将已死的条目从 registry 移除。只清死容器,绝不碰活着的(并发安全)。

**2. 任务启动前 — 快照 `pre_run_ids`**
清扫完成后,把 registry 现存 ID 保存为 `pre_run_ids` 集合。

**3. 任务结束 `finally` — 隔离清理**
`cleanup_task_sandboxes(pre_run_ids=pre_run_ids, ...)`:
- Registry 来源的 ID:只清**不在** `pre_run_ids` 里的(即本次运行新建的)。
- `plan.json` 来源的 ID:全清(agent 明确写入,归属本次运行)。

效果:并发跑两个进程 A/B → A 的 finally 只清 A 的 sandbox,B 的不受影响。

---

## 7. 实现文件一览

| 路径 | 角色 |
|---|---|
| [docker/sandbox/Dockerfile](../docker/sandbox/Dockerfile) | 沙盒镜像定义 |
| [docker/sandbox/build.sh](../docker/sandbox/build.sh) | 一键 build |
| [docker/sandbox/.dockerignore](../docker/sandbox/.dockerignore) | 最小化 build context |
| [miroflow/tool/mcp_servers/code_sandbox_docker.py](../miroflow/tool/mcp_servers/code_sandbox_docker.py) | MCP server 实现(含 reaper) |
| [miroflow/utils/sandbox_cleanup.py](../miroflow/utils/sandbox_cleanup.py) | 任务结束清理管线(artifact cp + 报告重写 + docker rm) |
| [config/tool/tool-code-sandbox-docker.yaml](../config/tool/tool-code-sandbox-docker.yaml) | MCP server 注册 |
| [config/agent_multi_deep_research_compute_docker.yaml](../config/agent_multi_deep_research_compute_docker.yaml) | Agent 编排(Docker 后端版) |
| [config/prompts/prompt_compute_worker.yaml](../config/prompts/prompt_compute_worker.yaml) | Worker prompt(含 Formatting Conventions) |
| [config/prompts/prompt_outer_deep_research_compute.yaml](../config/prompts/prompt_outer_deep_research_compute.yaml) | Main agent prompt(含父任务收尾指示) |
| [scripts/run_single_task.py](../scripts/run_single_task.py) | 入口脚本(preflight check + orphan sweep + pre_run_ids 快照 + finally cleanup) |
| `pyproject.toml`(局部) | `[sandbox-docker]` optional deps |

**E2B 后端的所有文件均未修改。**

---

## 8. 验证计划

### 8.1 标准题目

复用 [deep_research_compute_sandbox.md §8](deep_research_compute_sandbox.md#8-验证计划-3-阶段) 的三阶段题目,
跑 Docker 后端 yaml:

```bash
uv run python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute_docker.yaml \
  --output-dir logs/single_task_tests_docker \
  --task-question "<阶段 1/2/3 题目>"
```

### 8.2 Docker 后端特定检查清单

**启动阶段**

| 检查项 | 期望值 |
|---|---|
| daemon 未起时运行 | stdout 打印 `[Docker preflight] ERROR` 并立即退出,不进入任务 |
| 镜像不存在时运行 | stdout 打印 `[Docker preflight] ERROR` 含 `build.sh` 提示并退出 |
| 有上次 crash 孤儿时运行 | stdout 打印 `[Sandbox sweep] removed N orphan(s): [...]` |

**任务执行中**

| 检查项 | 期望值 |
|---|---|
| `docker ps --filter label=miroflow.sandbox=1` | 1 容器,状态 Up |

**任务结束后**

| 检查项 | 期望值 |
|---|---|
| stdout `[Sandbox cleanup]` 行 | `ids=[...]  copied=N dirs  destroyed=[...]` |
| `docker ps -a --filter label=miroflow.sandbox=1` | 0 容器 |
| `logs/sandboxes/registry.json` | `{}` |
| `<output_dir>/artifacts/task_0/` | 包含沙盒产出文件 |
| 报告里 PNG 引用格式 | `![name](artifacts/task_0/name.png)` |
| 报告里 CSV 引用格式 | `[name](artifacts/task_0/name.csv)` |
| 报告里数学公式 | 使用 `$$...$$`,不含 `\[...\]` |
| `plan.json` 顶层 task 0 status | `done` |
| 阶段 3 跨 worker 数据共享 | `/home/user/task_<plan_item_id>/` 下文件在 compute call 2 中可读 |

### 8.3 已通过的回归验证(2026-05-25)

题目: 下载 CO2 数据 CSV,计算中美 2000-2014 CAGR,画折线图 PNG

```
[Sandbox cleanup] ids=['sbx_9c5953acde5d', 'sbx_0e440a671a3e']
                  copied=2 dirs  destroyed=['sbx_9c5953acde5d', 'sbx_0e440a671a3e']
```

产出:
```
artifacts/task_0/
├── fossil-fuel-co2-emissions-by-nation.csv   969 KB
├── china_usa_co2_2000_2014.csv                 1 KB
├── cagr_comparison.csv                         1 KB
└── china_usa_co2_2000_2014.png                70 KB
```

registry.json = `{}`、docker ps = 0 容器、报告 9 处引用全部重写、plan.json task 0 = done。
