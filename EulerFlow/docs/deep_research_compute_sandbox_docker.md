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
- 自动超时回收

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
| `docker/sandbox/Dockerfile` | **新增** (本地沙盒镜像) |
| `docker/sandbox/build.sh` | **新增** (一键 build) |
| `pyproject.toml` | **小改** (加 `[sandbox-docker]` optional deps) |

---

## 2. 接口契约(为什么 prompt 一行不用改)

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

后果:
- [prompt_outer_deep_research_compute.yaml](../config/prompts/prompt_outer_deep_research_compute.yaml) 不动
- [prompt_compute_worker.yaml](../config/prompts/prompt_compute_worker.yaml) 不动
- 所有 middleware 不动
- plan notes 里 `sandbox_id=` 注入路径不动

切换后端 = 换一份 agent yaml。

---

## 3. 运行时架构

```
MCP server (Python 进程, FastMCP stdio)
  │
  ├─ 持久注册表  ./logs/sandboxes/registry.json
  │     sandbox_id → (container_name, host_port, kernel_id, expires_at)
  │
  ├─ 后台 reaper task (每 30s 扫一遍, 过期 docker rm)
  │
  └─ 每个 sandbox_id
        │
        └─ Docker 容器 (image: miroflow-sandbox:latest)
              │
              └─ jupyter kernelgateway (:8888 容器内 → 宿主随机端口)
                    │
                    └─ 1 个 long-lived python3 kernel  ← 变量状态在这
```

### 关键设计点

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

### 启动恢复(MCP server 重启场景)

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

**含义:**MCP server 崩溃/重启不会立即丢沙盒,但 kernel 内存状态会在"容器还在 / kernel 没了"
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

### 4.2 跑题

```bash
uv run python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute_docker.yaml \
  --output-dir logs/single_task_tests \
  --task-question "你的研究问题"
```

E2B 版仍可继续用,不互相影响:
```bash
uv run python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute.yaml \
  --output-dir logs/single_task_tests \
  --task-question "你的研究问题"
```

### 4.3 资源/网络/超时调优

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
| `DEFAULT_TIMEOUT` | `600` | 沙盒空闲多少秒被回收 |

### 4.4 手动清理

```bash
# 清理所有 miroflow 沙盒容器(MCP 进程外)
uv run python -m miroflow.tool.mcp_servers.code_sandbox_docker --cleanup

# 等价命令
docker ps -a --filter label=miroflow.sandbox=1 -q | xargs -r docker rm -f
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
| 自动回收 | E2B `set_timeout` | 本地 reaper |
| 调试 | E2B dashboard | `docker logs <sandbox_id>` |
| 前置依赖 | `E2B_API_KEY` | Docker Desktop / WSL2 daemon |

---

## 6. 已知风险

### R1 — Docker daemon 必须在跑
启动 MCP server 前 daemon 没起来 → `create_sandbox` 第一次调用即报错。
**对策**:Windows 上把 Docker Desktop 设为开机启动;CI 环境用 docker-in-docker 或外部 daemon 的 socket。

### R2 — 镜像首次 pull/build 不在沙盒生命周期内
`miroflow-sandbox:latest` 不存在时 `create_sandbox` 返回错误并提示 `build.sh`。
**对策**:首次部署在 README 里把 `./docker/sandbox/build.sh` 写进 setup 步骤。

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

---

## 7. 实现文件一览

| 路径 | 角色 |
|---|---|
| [docker/sandbox/Dockerfile](../docker/sandbox/Dockerfile) | 沙盒镜像定义 |
| [docker/sandbox/build.sh](../docker/sandbox/build.sh) | 一键 build |
| [docker/sandbox/.dockerignore](../docker/sandbox/.dockerignore) | 最小化 build context |
| [miroflow/tool/mcp_servers/code_sandbox_docker.py](../miroflow/tool/mcp_servers/code_sandbox_docker.py) | MCP server 实现 |
| [config/tool/tool-code-sandbox-docker.yaml](../config/tool/tool-code-sandbox-docker.yaml) | MCP server 注册 |
| [config/agent_multi_deep_research_compute_docker.yaml](../config/agent_multi_deep_research_compute_docker.yaml) | Agent 编排(Docker 后端版) |
| `pyproject.toml`(局部) | `[sandbox-docker]` optional deps |

**E2B 后端的所有文件均未修改。**

---

## 8. 验证计划

复用 [deep_research_compute_sandbox.md §8](deep_research_compute_sandbox.md#8-验证计划-3-阶段) 的三阶段题目,
跑 Docker 后端 yaml,期望观察值完全相同(因为接口契约一致):

```bash
python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute_docker.yaml \
  --output-dir logs/single_task_tests_docker \
  --task-question "<阶段 1/2/3 题目>"
```

额外的 Docker 后端特定检查:

| 检查 | 期望 |
|---|---|
| 跑前 `docker ps --filter label=miroflow.sandbox=1` | 0 容器 |
| 阶段 2 跑中 `docker ps --filter label=miroflow.sandbox=1` | 1 容器,状态 Up |
| 阶段 2 跑完后(15 分钟,超过 600s timeout) | 0 容器(reaper 已回收) |
| `./logs/sandboxes/registry.json` 在沙盒回收后 | 该 sandbox_id 已删除 |
| 阶段 3 跨 worker 数据共享 | `/home/user/task_<plan_item_id>/` 下文件在 compute call 2 中可读 |
