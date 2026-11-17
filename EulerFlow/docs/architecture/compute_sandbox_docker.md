
# Deep Research × Local Docker Sandbox 集成

> 在 [compute_sandbox_e2b.md](compute_sandbox_e2b.md) 描述的 E2B 沙盒架构之上,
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

### 3.2.1 三层产物持久化机制(Defence in Depth)

沙盒产物(CSV、图表、模型权重等)是计算任务最重要的输出。
单一收集路径存在失效风险(worker 进程 SIGKILL、reaper TTL 抢先销毁容器、finally 块未执行等),
因此采用**三层递进防御**,确保产物在任何故障场景下都有一条路径存活:

```
compute-worker 在沙盒中产生文件
       │
       ▼
  ┌──────────────────────────────────────────────────────────┐
  │  Layer 1: Agent 主动下载 (尽力而为,最高优先级)           │
  │  prompt_compute_worker.yaml 指导 Agent 在写报告前        │
  │  主动调用 download_file_from_sandbox_to_local             │
  │  下载 CSV、图表等关键产物到本地 logs/tmpfiles/            │
  └──────────────────────┬───────────────────────────────────┘
                         │ 如果 Agent 漏下载 / 出错
                         ▼
  ┌──────────────────────────────────────────────────────────┐
  │  Layer 2: 任务清理管线 (finally 块,主路径)               │
  │  cleanup_task_sandboxes() / DockerBackend.finalize()      │
  │  docker cp /home/user/task_* → <output_dir>/artifacts/    │
  │  + report markdown artifact 引用重写                      │
  │  + docker rm -f + registry 清理                           │
  └──────────────────────┬───────────────────────────────────┘
                         │ 如果 finally 未执行 / 容器已被 reaper 销毁
                         ▼
  ┌──────────────────────────────────────────────────────────┐
  │  Layer 3: 基础设施兜底归档 (_archive_sandbox_artifacts)  │
  │  code_sandbox_docker.py::_destroy_sandbox 在 container   │
  │  .remove() 之前自动归档到                                │
  │  {batch_dir}/{model}/sandbox_archives/{sandbox_id}/      │
  │  (由 SANDBOX_ARCHIVE_DIR 环境变量控制,跟随 batch 输出)    │
  │                                                          │
  │  run_eval_batch.py::_collect_sandbox_artifacts 在 task    │
  │  完成后读 plan.json 提取 sandbox_id,将归档产物搬移到     │
  │  {model_dir}/artifacts/{task_id}/                         │
  └──────────────────────────────────────────────────────────┘
```

**各层的故障覆盖矩阵:**

| 故障场景 | Layer 1 (Agent 下载) | Layer 2 (finally cp) | Layer 3 (infra 归档) |
|---|---|---|---|
| 正常完成 | ✅ | ✅ | ✅ (备用) |
| Agent 漏下载 | ❌ | ✅ | ✅ (备用) |
| Worker 进程 SIGKILL | ❌ | ❌ (finally 不执行) | ✅ |
| Reaper TTL 抢先销毁 | ❌ | ❌ (容器已消失) | ✅ |
| 容器已被手动 rm | ❌ | ❌ | ❌ (容器已不存在) |

**实现定位与要点:**

#### Layer 1: Agent 主动下载

| 位置 | 说明 |
|---|---|
| `config/prompts/prompt_compute_worker.yaml` **L217** | `download_file_from_sandbox_to_local` 工具说明:从"仅特殊情况使用"改为"完成计算后**主动下载**关键输出文件" |
| `config/prompts/prompt_compute_worker.yaml` **L63-68** | 新增 `## Proactive Artifact Download` 段落:要求 Agent 在写报告前下载 CSV、图表、模型权重 |

#### Layer 2: 任务清理管线 (已有,此次未改动)

| 位置 | 说明 |
|---|---|
| `miroflow/utils/sandbox_cleanup.py` **L187-208** | `_copy_artifacts()`:遍历 `task_*` 目录,`docker cp` 拷出 |
| `miroflow/utils/sandbox_cleanup.py` **L315-408** | `cleanup_task_sandboxes()`:完整管线(cp → 报告重写 → rm → prune) |
| `miroflow/workspace/backend.py` **L147-233** | `DockerBackend.finalize()`:封装 cleanup + file_manifest |
| `scripts/run_single_task.py` **L274-335** | `finally` 块调用 `DockerBackend.finalize()` / `cleanup_task_sandboxes()` |
| `scripts/run_eval_batch.py` **L279-303** | `_eval_worker` `finally` 块:run-layout 模式调用 `cleanup_task_sandboxes()` |

#### Layer 3: 基础设施兜底归档

**3a. MCP server 侧 — 容器销毁前归档:**

| 位置 | 说明 |
|---|---|
| `miroflow/tool/mcp_servers/code_sandbox_docker.py` **L86-91** | `SANDBOX_ARCHIVE_DIR` 配置:读 env `SANDBOX_ARCHIVE_DIR`,未设则回退 `SANDBOX_REGISTRY_DIR/artifacts` |
| `miroflow/tool/mcp_servers/code_sandbox_docker.py` **L337-400** | `_archive_sandbox_artifacts()`:find 列文件 → `get_archive` tar 流 → 解压到 `SANDBOX_ARCHIVE_DIR/{sandbox_id}/` |
| `miroflow/tool/mcp_servers/code_sandbox_docker.py` **L412** | `_destroy_sandbox()` 调用点:在 `container.remove(force=True)` **之前**调用 |

**3b. Harness 侧 — 归档产物搬移:**

| 位置 | 说明 |
|---|---|
| `scripts/run_eval_batch.py` **L315-397** | `_collect_sandbox_artifacts()`:读 plan JSON 提取 `sandbox_id`,将 `sandbox_archives/{sid}/` 搬移到 `artifacts/{task_id}/` |
| `scripts/run_eval_batch.py` **L500-512** | 调用点:`run_eval_tasks` 中每个 task 完成后的回调 |
| `scripts/run_eval_batch.py` **L450** | `_sandbox_archive_dir` 计算:`model_dir / "sandbox_archives"` |

**3c. 归档路径注入 — 跟随 batch/run 输出:**

| 位置 | 说明 |
|---|---|
| `scripts/run_eval_batch.py` **L126, L194** | `_eval_worker` 接收 `sandbox_archive_dir` 参数,设 env `SANDBOX_ARCHIVE_DIR`(MCP 子进程继承) |
| `scripts/run_single_task.py` **L96** | RunLayout 模式:设 `SANDBOX_ARCHIVE_DIR` = `layout.run_dir / "sandbox_archives"` |
| `scripts/run_single_task.py` **L102** | Flat 模式:设 `SANDBOX_ARCHIVE_DIR` = `output_dir / "sandbox_archives"` |

#### Layer 2 与 Layer 3 的协作关系

两层**互补而非重复**。正常路径下 Layer 2 的 `cleanup_task_sandboxes` 在 worker `finally` 中
直接从**活着的容器** `docker cp` 产物 → 然后 `docker rm` → MCP server 的 `_destroy_sandbox`
不会被触发(容器已不存在) → Layer 3 的 `sandbox_archives/` 目录为空 → `_collect_sandbox_artifacts`
直接返回 0,**零开销**。

Layer 3 仅在 Layer 2 失效时才有实际产出:worker 被 SIGKILL(`finally` 不执行)、reaper TTL
抢先调用 `_destroy_sandbox`(`_archive_sandbox_artifacts` 在 rm 前归档)、或并发场景下容器
被其他进程销毁。

#### 防跨批次污染（Anti Cross-Batch Contamination）

问题:上一次 batch 的孤儿 sandbox（进程 crash 后遗留）被当前 MCP server 的 reaper 回收时,
`_archive_sandbox_artifacts` 会把旧容器的产物写入**当前** batch 的 `sandbox_archives/`。

**双重防护:**

| 防护层 | 位置 | 机制 |
|---|---|---|
| ① Preflight 清扫 | `run_eval_batch.py` `run_eval_tasks()` 开头 / `run_single_task.py` `main()` 开头 | 调用 `sweep_orphan_registrations()` 从 registry 中移除已死容器条目,使 reaper 不再认领它们 |
| ② Boot-time 校验 | `code_sandbox_docker.py` `_archive_sandbox_artifacts()` | 检查 `handle.created_at < _G.boot_time`:若容器在本 MCP server 启动前就已存在（被 `_adopt_orphan_containers` 接管的旧容器）则**跳过归档**,只做 `container.remove` |

两层互补:
- Preflight 清扫在任务启动前就把大部分孤儿从 registry 删除 → reaper 的 expired 列表不含它们。
- Boot-time 校验兜底处理清扫遗漏的情况（race condition、并发 MCP server 等）。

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
| Artifact 落盘 | 三层防御:Agent 主动下载 → finally docker cp → infra 兜底归档(§3.2.1) | PNG 自动转 `![]()`;CSV/其他转 `[]()` |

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
| `SANDBOX_REGISTRY_DIR` | `./logs/sandboxes` | 句柄落盘目录; **eval/single_task 自动设为** ``<model_dir>/sandboxes/<task_id>/`` (scheme B §R8) |
| `EULER_TASK_ID` | (空) | eval worker 自动注入; 写入 Docker label ``miroflow.task_id`` 并限制 orphan adopt |
| `SANDBOX_ARCHIVE_DIR` | `SANDBOX_REGISTRY_DIR/artifacts` | 兜底归档目录(§3.2.1);`run_eval_batch` / `run_single_task` 自动设为 batch/run 内部路径 |
| `SANDBOX_BOOT_TIMEOUT` | `30` | 等 kernel gateway ready 的秒数 |
| `SANDBOX_REAPER_INTERVAL` | `30` | 后台回收扫描间隔 |
| `DEFAULT_TIMEOUT` | `600` | 沙盒空闲多少秒被 reaper 标为过期 |
| `SANDBOX_DEBUG` | (空=关) | **Debug 模式总开关**:录制操作生成 `.ipynb` 回放 + 结束不删容器 + 打印检查提示。见 §4.6 |
| `SANDBOX_KEEP_ALIVE` | (空=关) | 只保活不录制的轻量旁路;`SANDBOX_DEBUG=1` 已隐含保活 |

### 4.6 Debug 模式(`SANDBOX_DEBUG=1`)

默认关闭,正常 / eval 跑零开销、零行为变化。打开后做三件事:

**① 操作录制 → 可回放 `.ipynb`**
每次 `run_python_code` / `run_command` 被旁路录到 `logs/sandboxes/ops/<sandbox_id>.jsonl`
(纯旁路,不改 `CommandResult(...)` 返回串)。任务收尾时由 `sandbox_replay.py` 生成
`<output_dir>/artifacts/<sandbox_id>.replay.ipynb`——每个 cell 一次调用,按序排列,error
traceback 保留。VS Code / Jupyter 直接打开即可逐 cell 复查、甚至重跑。

> **图片内联的关键**:镜像用 `MPLBACKEND=Agg`,模型通常用 `plt.savefig('x.png')` 把图**写盘**
> (而非 `plt.show()`),此时 kernel 协议**不发** `image/png`,录制端抓不到内联图。因此 replay 构建时
> 会扫描 cell 源码里出现的图片文件名(`*.png/jpg/...`),在已拷出的 `artifacts/` 里找到对应文件,
> **base64 嵌进该 cell 的 display_data**——savefig 的图照样内联显示。`plt.show()` 直出的内联图则原样保留,不重复。

**② 结束不删容器(保活)**
`finally` 仍先 `docker cp` artifact + 重写 report(顺序不变),只**跳过** `docker rm` 与
registry prune。活的 `/home/user` + kernel 留给人看。保活容器跨 run 存活(下次 run 的
`pre_run_ids` 快照含它 → 不杀;`sweep_orphan_registrations` 只清死容器 → 不动它),
需手动清理。

**③ 宿主侧 Jupyter Lab 直连活 kernel**
保活后 stdout 打印每个 sandbox 的 host_port 与现成命令。镜像只装 kernel_gateway(无 Lab),
但 gateway 讲标准 Jupyter 协议,宿主侧 Lab 可用 `--gateway-url` 直连容器里那个**活着的 worker
kernel**,看到真实变量状态:

```bash
pip install jupyterlab   # 宿主一次性
jupyter lab --gateway-url=http://localhost:<host_port> --GatewayClient.auth_token=''
# 或直接进容器
docker exec -it <sandbox_id> bash
```

**手动清理保活容器**

```bash
python -m miroflow.tool.mcp_servers.code_sandbox_docker --cleanup
# 或见 §4.5
```

> 另有 `SANDBOX_DEBUG_KERNEL=1`(已存在、独立):只打 WebSocket/kernel 协议帧诊断到 stderr,
> 用于排查"kernel 不响应",与本 Debug 模式正交。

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
| Artifact 落盘 | 需手动 download | 三层防御:Agent 主动下载 → finally docker cp → infra 兜底归档(§3.2.1) |
| 调试 | E2B dashboard | `docker logs <sandbox_id>`;`SANDBOX_DEBUG=1` 录 `.ipynb` 回放 + 保活 + Lab 直连(§4.6) |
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

### R8 — finally cleanup 在并发场景下会误删 ✅ 已修复（scheme B 增强, 2026-06）

**原修复 (pre_run_ids + sweep)** 仍保留, 但仅靠 registry 差集在并发重叠时不够:
worker A 的 ``pre_run_ids`` 快照若早于 worker B 建 sandbox, A 的 finally 仍可能从 registry 收到 B 的 id。

**Scheme B (2026-06)** 三层加固:

**B1 — 每 task 独立 registry 目录**

``run_eval_batch._eval_worker`` / ``run_single_task`` 在 ``build_agent`` **之前**设置:

```text
SANDBOX_REGISTRY_DIR = <model_dir>/sandboxes/<task_id>/
EULER_TASK_ID        = <task_id>
```

MCP 子进程继承 env; ``_persist_registry`` 整文件覆盖只影响本 task 的
``sandboxes/<task_id>/registry.json``, 不再踩踏全局 ``logs/sandboxes/registry.json``。

**B2 — cleanup 以 task 日志为准 (log-first)**

``sandbox_cleanup._collect_sandbox_ids`` 优先级改为:

1. console / trace 里的 ``sbx_*`` (主来源)
2. ``plan.json`` notes 里的 ``sandbox_id=...``
3. registry 差集 — **仅当 (1)(2) 均为空** 时 fallback (兼容无 log 的旧路径)

这样 worker A 的 cleanup **不会**因 registry 里有多余 stray id 而去 ``docker rm`` B 的容器。

**B3 — Docker label + adopt 过滤**

``create_sandbox`` 写入 ``miroflow.task_id=<EULER_TASK_ID>`` label。
``_adopt_orphan_containers`` 在 ``EULER_TASK_ID`` 已设时 **只领养同 task_id 的容器**,
跳过无 label 或其他 task 的 orphan。

| 文件 | 改动 |
|---|---|
| ``scripts/run_eval_batch.py`` | worker 设 per-task ``SANDBOX_REGISTRY_DIR`` + ``EULER_TASK_ID`` |
| ``scripts/run_single_task.py`` | 同上; sweep/pre_run 移到 agent 初始化前 |
| ``miroflow/utils/sandbox_cleanup.py`` | ``_collect_sandbox_ids`` log-first |
| ``miroflow/tool/mcp_servers/code_sandbox_docker.py`` | ``_sandbox_container_labels`` + adopt 过滤 |

**压测 (无 API key)**

| 测试 | 命令 | 结果 |
|---|---|---|
| 单元 (mock docker) | ``pytest tests/utils/test_sandbox_task_isolation.py -q`` | **3 passed** |
| registry/cleanup 回归 | ``pytest tests/utils/test_batch_task_artifacts.py::test_collect_sandbox_ids_* -q`` | **2 passed** |
| Docker 端到端 | ``uv run python scripts/smoke_test_sandbox_isolation.py`` | **ALL PASSED** (2026-06-27) |

``smoke_test_sandbox_isolation.py`` 验证项:

1. ``q_iso_a`` / ``q_iso_b`` 各写 ``sandboxes/<task_id>/registry.json``, key 集合不相交
2. 两容器 ``docker inspect`` → ``miroflow.task_id`` label 与 task 一致
3. 仅带 A 的 console log 跑 cleanup → 只 destroy/copy ``sbx_*`` of A; B 容器仍为 running
4. B 的 cleanup 独立成功, ``workspace/results/marker.txt`` 正确落到 ``artifacts/``

**尚未覆盖**: ``max_concurrent>1`` 下真实 ProcessPool 并行 + 长 idle TTL; 建议配合 ``DEFAULT_TIMEOUT=3600`` 再跑 eval batch 验证。

**旧描述 (仍部分有效)**:

**1. 任务启动前 — 孤儿清扫(`sweep_orphan_registrations`)**
在 ``asyncio.run()`` 之前调用:``docker inspect`` 确认每个 registry 条目的容器是否仍在运行,
将已死的条目从 registry 移除。只清死容器,绝不碰活着的(并发安全)。

**2. 任务启动前 — 快照 ``pre_run_ids``**
清扫完成后,把 registry 现存 ID 保存为 ``pre_run_ids`` 集合。

**3. 任务结束 ``finally`` — 隔离清理**
``cleanup_task_sandboxes(pre_run_ids=pre_run_ids, ...)``:
- Registry 来源的 ID:只清**不在** ``pre_run_ids`` 里的(即本次运行新建的) — **且仅 log/plan 为空时启用**。
- ``plan.json`` 来源的 ID:全清(agent 明确写入,归属本次运行)。
- console/trace 来源: **优先**, 只收本 task log 中出现过的 ``sbx_*``。

效果: 串行 eval (``max_concurrent=1``) 下 registry 与 cleanup 均按 task 隔离;
并发 worker 不再因全局 registry 差集误删邻居 sandbox (压测见上表)。

### R9 — MCP per-call 短连接偶发卡死 ✅ 已补防护

**现象**: sandbox + Docker 路径每 3–4 次跑复现 1 次:worker 已返回 tool_call 后
`[Turn N]` 完全静默几分钟,`step_logs` 停在 LLM span_end 之后,没有后续
`execute_tool_call` 的 span_start。

**根因**: 默认实现每次工具调用都重新 spawn MCP server 子进程 → initialize →
call_tool → 退出(per-call 短连接),死锁窗口出现在 spawn / handshake / call_tool / close
四个点上。这也是 §3.1 reaper 在 stdio 模式下失活的同一根因——MCP server 进程每次只活几秒。

**已落地的两层防护**(完整设计见 [../design/mcp_session_pool.md](../design/mcp_session_pool.md)):
- **超时兜底(默认生效)**: `MCP_CALL_TIMEOUT`(默认 240s)/ `MCP_INIT_TIMEOUT`(默认 30s)
  包 `asyncio.wait_for`,卡死最多 240s 弹回 LLM 友好错误自动重试。
- **Session Pool 长连接(已落地,默认关)**: `MCP_USE_SESSION_POOL=1` 让每个 MCP server
  在 `ToolManager` 生命周期内只 spawn 一次,根治反复 spawn 的死锁窗口,同时让 reaper 进程长存可跑。

架构层概览见 [harness.md §八](harness.md#八mcp-传输层可靠性)。

---

## 7. 实现文件一览

| 路径 | 角色 |
|---|---|
| [docker/sandbox/Dockerfile](../docker/sandbox/Dockerfile) | 沙盒镜像定义 |
| [docker/sandbox/build.sh](../docker/sandbox/build.sh) | 一键 build |
| [docker/sandbox/.dockerignore](../docker/sandbox/.dockerignore) | 最小化 build context |
| [miroflow/tool/mcp_servers/code_sandbox_docker.py](../miroflow/tool/mcp_servers/code_sandbox_docker.py) | MCP server 实现(含 reaper + `_archive_sandbox_artifacts` 兜底归档) |
| [miroflow/utils/sandbox_cleanup.py](../miroflow/utils/sandbox_cleanup.py) | 任务结束清理管线(artifact cp + 报告重写 + docker rm) |
| [config/tool/tool-code-sandbox-docker.yaml](../config/tool/tool-code-sandbox-docker.yaml) | MCP server 注册 |
| [config/agent_multi_deep_research_compute_docker.yaml](../config/agent_multi_deep_research_compute_docker.yaml) | Agent 编排(Docker 后端版) |
| [config/prompts/prompt_compute_worker.yaml](../config/prompts/prompt_compute_worker.yaml) | Worker prompt(含 Formatting Conventions + 主动下载指导 §3.2.1-L1) |
| [config/prompts/prompt_outer_deep_research_compute.yaml](../config/prompts/prompt_outer_deep_research_compute.yaml) | Main agent prompt(含父任务收尾指示) |
| [scripts/run_single_task.py](../scripts/run_single_task.py) | 入口脚本(preflight check + orphan sweep + pre_run_ids 快照 + finally cleanup) |
| [scripts/run_eval_batch.py](../scripts/run_eval_batch.py) | 批量 eval 入口(含 `_collect_sandbox_artifacts` 归档搬移 §3.2.1-L3) |
| [scripts/smoke_test_sandbox_isolation.py](../scripts/smoke_test_sandbox_isolation.py) | Scheme B 隔离压测(无 API key, 需 Docker) |

**E2B 后端的所有文件均未修改。**

---

## 8. 验证计划

### 8.1 标准题目

复用 [compute_sandbox_e2b.md §8](compute_sandbox_e2b.md#8-验证计划-3-阶段) 的三阶段题目,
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
