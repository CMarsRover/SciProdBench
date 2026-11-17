# 技术学习手册：E2B / Docker 沙箱 / 云上 RL 训练

> **目标读者**：EulerFlow 开发者 & 维护者
> **关联项目**：EulerMind / EulerFlow (miroflow)
> **最后更新**：2026-06

---

## 目录

1. [Docker 基础与进阶](#1-docker-基础与进阶)
2. [E2B 云沙箱平台](#2-e2b-云沙箱平台)
3. [EulerFlow 沙箱架构 — Docker vs E2B 双后端](#3-eulerflow-沙箱架构--docker-vs-e2b-双后端)
4. [Jupyter Kernel Gateway — 容器内代码执行](#4-jupyter-kernel-gateway--容器内代码执行)
5. [MCP (Model Context Protocol) 工具层](#5-mcp-model-context-protocol-工具层)
6. [云上 RL 训练基础](#6-云上-rl-训练基础)
7. [附录：EulerFlow 现有文档索引](#7-附录eulerflow-现有文档索引)

---

## 1. Docker 基础与进阶

### 1.1 Docker 是什么

Docker 是一个**容器化平台**，将应用及其依赖打包成轻量级、可移植的容器，与虚拟机相比：

| 对比项 | 虚拟机 (VM) | Docker 容器 |
|--------|-------------|-------------|
| 隔离级别 | 完整 OS 内核 | 共享宿主内核，namespace 隔离 |
| 启动速度 | 分钟级 | 秒级 |
| 体积 | GB 级 | MB~GB（取决于镜像） |
| 性能损耗 | 5-15% | <3%（几乎原生） |
| 典型用途 | 多租户生产环境 | 应用打包/CI/开发环境/沙箱 |

### 1.2 核心概念

```
Dockerfile          ──build──▶  Image (镜像)   ──run──▶  Container (容器)
(构建蓝图)                       (只读模板)                (运行实例)
```

- **Dockerfile**：定义镜像的构建步骤（FROM / RUN / COPY / CMD 等）
- **Image（镜像）**：只读的分层文件系统快照，可推送到 Docker Hub 或私有 registry
- **Container（容器）**：镜像的运行实例，有自己的进程空间、网络栈、文件系统（可写层）
- **Registry**：存储/分发镜像的服务（Docker Hub、AWS ECR、阿里云 ACR 等）
- **Volume**：持久化存储，容器删除后数据不丢失
- **Network**：容器间通信（bridge、host、overlay 等模式）

### 1.3 常用命令速查

```bash
# ─── 镜像操作 ───
docker build -t myimage:v1 .             # 从 Dockerfile 构建镜像
docker images                             # 列出本地镜像
docker pull python:3.11-slim             # 从 registry 拉镜像
docker push myrepo/myimage:v1            # 推送到 registry
docker rmi myimage:v1                    # 删除镜像

# ─── 容器操作 ───
docker run -d --name my-app myimage:v1   # 后台启动容器
docker run -it myimage:v1 bash           # 交互式进入容器
docker ps                                # 列出运行中容器
docker ps -a                             # 列出所有容器（含已停止）
docker stop my-app                       # 优雅停止
docker rm my-app                         # 删除容器
docker rm -f my-app                      # 强制删除（即使运行中）
docker exec -it my-app bash              # 进入运行中容器
docker logs my-app                       # 查看容器日志

# ─── 文件操作 ───
docker cp my-app:/home/user/result.csv ./  # 从容器拷出文件
docker cp ./data.csv my-app:/home/user/    # 拷入文件

# ─── 资源限制 ───
docker run -d \
  --memory=2g \                          # 内存上限
  --cpus=2 \                             # CPU 核数
  --pids-limit=512 \                     # 进程数上限
  -p 8888:8888 \                         # 端口映射
  myimage:v1

# ─── 清理 ───
docker system prune                      # 清理悬挂资源
docker volume prune                      # 清理未使用 volume
```

### 1.4 Dockerfile 编写指南

以 EulerFlow 的沙箱镜像为例（`docker/sandbox/Dockerfile`）：

```dockerfile
# 1. 基础镜像 — 选择精简版减小体积
FROM python:3.11-slim

# 2. 系统依赖 — 合并 RUN 减少层数
RUN apt-get update && apt-get install -y --no-install-recommends \
        wget curl ca-certificates git \
        build-essential \
        libgomp1 \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# 3. 非 root 用户 — 安全最佳实践
RUN useradd -m -u 1000 user
USER user
WORKDIR /home/user

# 4. Python 依赖 — 分层安装（利用构建缓存）
RUN pip install --no-cache-dir --user "jupyter_kernel_gateway==2.5.*" ipykernel
RUN pip install --no-cache-dir --user numpy pandas scipy matplotlib

# 5. 暴露端口
EXPOSE 8888

# 6. 启动命令
CMD ["jupyter", "kernelgateway"]
```

**Dockerfile 最佳实践**：

| 实践 | 说明 |
|------|------|
| 使用 `-slim` 基础镜像 | 体积从 ~900MB 降到 ~150MB |
| 合并 `RUN` + 清理 apt cache | 减少镜像层数和体积 |
| 非 root 用户运行 | 降低容器逃逸风险 |
| 分层安装依赖 | 修改频率低的放前面，利用 Docker 层缓存 |
| `.dockerignore` | 避免把不需要的文件送入构建上下文 |
| 固定版本号 | `python:3.11-slim` 而非 `python:latest`，保证可复现 |

### 1.5 Docker Compose（多容器编排）

当你需要同时运行多个服务（如 web + database + sandbox）时使用：

```yaml
# docker-compose.yml
version: "3.9"
services:
  web:
    build: ./web_app
    ports: ["8000:8000"]
    depends_on: [db]
    environment:
      DATABASE_URL: postgresql://user:pass@db:5432/mydb

  db:
    image: postgres:16
    volumes: ["pgdata:/var/lib/postgresql/data"]
    environment:
      POSTGRES_PASSWORD: pass

  sandbox:
    image: miroflow-sandbox:latest
    deploy:
      resources:
        limits:
          memory: 2g
          cpus: "2"

volumes:
  pgdata:
```

```bash
docker compose up -d      # 后台启动所有服务
docker compose logs -f     # 查看实时日志
docker compose down        # 停止并删除所有服务
```

### 1.6 Docker 网络模型

```
┌─ Host Machine ──────────────────────────────────────┐
│                                                     │
│  ┌─ docker0 (bridge) ──────────────────┐            │
│  │  172.17.0.0/16                      │            │
│  │                                     │            │
│  │  ┌─ Container A ─┐  ┌─ Container B ─┐           │
│  │  │ 172.17.0.2     │  │ 172.17.0.3    │           │
│  │  │ :8888    ◄─────┼──┼── :8888       │           │
│  │  └────────────────┘  └───────────────┘           │
│  └─────────────┬───────────────────────┘            │
│                │ -p 9999:8888                       │
│  Host :9999 ◄──┘                                    │
│                ▲                                    │
│                │ 外部访问                             │
└────────────────┼────────────────────────────────────┘
                 │
            客户端请求
```

- **bridge**（默认）：容器在私有网络中互通，通过端口映射暴露给宿主
- **host**：容器直接使用宿主网络栈（性能最好，无隔离）
- **none**：无网络（完全隔离）

EulerFlow 沙箱使用 `bridge` 模式 + 随机端口映射 (`-p 0:8888`)。

### 1.7 Docker Python SDK

EulerFlow 使用 Python SDK（`docker>=7.0`）而非 CLI 来管理容器：

```python
import docker

client = docker.from_env()

# 创建容器（等同于 docker run）
container = client.containers.run(
    "miroflow-sandbox:latest",
    detach=True,
    mem_limit="2g",
    nano_cpus=2 * 10**9,      # 2 CPU
    pids_limit=512,
    ports={"8888/tcp": None},  # -p 0:8888 随机端口
    labels={"miroflow.sandbox": "1"},
    user="user",
    working_dir="/home/user",
)

# 在容器内执行命令（等同于 docker exec）
exit_code, output = container.exec_run(
    cmd=["bash", "-lc", "python my_script.py"],
    user="user",
    workdir="/home/user",
    demux=True,  # 分离 stdout/stderr
)

# 文件传输（等同于 docker cp）
# 上传：put_archive (tar stream → container)
import tarfile, io
tar_buf = io.BytesIO()
with tarfile.open(fileobj=tar_buf, mode="w") as tar:
    info = tarfile.TarInfo(name="data.csv")
    info.size = len(data_bytes)
    tar.addfile(info, io.BytesIO(data_bytes))
container.put_archive("/home/user", tar_buf.getvalue())

# 下载：get_archive (container → tar stream)
stream, stat = container.get_archive("/home/user/result.csv")

# 清理
container.remove(force=True)
```

---

## 2. E2B 云沙箱平台

### 2.1 E2B 是什么

[E2B](https://e2b.dev/) (Execute to Build) 是一个**云端代码执行沙箱**平台，专为 AI Agent 设计。核心理念是让 LLM Agent 在安全隔离的环境中执行任意代码。

```
你的应用 / Agent
     │
     │ API 调用
     ▼
┌─ E2B Cloud ──────────────────────────┐
│                                       │
│  ┌─ Sandbox (Firecracker microVM) ──┐ │
│  │  Ubuntu + Python + 预装包         │ │
│  │  /home/user/                      │ │
│  │  IPython kernel (持久状态)         │ │
│  │  Network access ✓                 │ │
│  │  File I/O ✓                       │ │
│  └───────────────────────────────────┘ │
│                                       │
│  自动超时回收 / 按使用计费              │
└───────────────────────────────────────┘
```

### 2.2 E2B vs 本地 Docker 对比

| 维度 | E2B 云沙箱 | 本地 Docker 沙箱 |
|------|------------|------------------|
| 部署 | 无需本地 Docker，API key 即用 | 需要安装 Docker，构建镜像 |
| 启动速度 | ~2s (Firecracker microVM) | ~3-5s (容器 + kernel 就绪) |
| 费用 | 按分钟计费（$0.001/min 起） | 只占本地资源，无额外费用 |
| 网络 | 沙箱可访问公网 | bridge 模式可出站 |
| 可定制 | 上传自定义模板 | 完全控制 Dockerfile |
| 调试 | 无法 ssh 进入 | `docker exec` 随时进入 |
| 离线可用 | 否 | 是 |
| 适用场景 | 快速原型/CI/无 Docker 环境 | 生产评测/大规模批量/数据敏感 |

### 2.3 E2B SDK 使用

```bash
pip install e2b-code-interpreter
```

```python
from e2b_code_interpreter import Sandbox
import os

# 创建沙箱
sandbox = Sandbox(
    template="base",            # 或自定义模板 ID
    timeout=600,                # 秒，超时自动销毁
    api_key=os.environ["E2B_API_KEY"],
)
print(sandbox.get_info().sandbox_id)  # "sbx_abc123..."

# 执行 Python 代码（IPython kernel，变量跨调用保留）
result = sandbox.run_code("""
import numpy as np
data = np.random.randn(1000)
mean = data.mean()
print(f"Mean: {mean:.4f}")
""")
print(result.text)  # "Mean: 0.0123"

# 执行 shell 命令
cmd_result = sandbox.commands.run("ls -la /home/user/")
print(cmd_result.stdout)

# 文件操作
sandbox.files.write("/home/user/config.json", '{"key": "value"}')
content = sandbox.files.read("/home/user/config.json")

# 下载二进制文件
data = sandbox.files.read("/home/user/plot.png", format="bytes")
with open("local_plot.png", "wb") as f:
    f.write(data)

# 重新连接到已有沙箱
sandbox2 = Sandbox.connect("sbx_abc123", api_key=os.environ["E2B_API_KEY"])

# 延长超时
sandbox.set_timeout(300)

# 沙箱超时后自动销毁，无需手动清理
```

### 2.4 E2B 自定义模板

```bash
# 安装 CLI
npm install -g @e2b/cli

# 登录
e2b auth login

# 从 Dockerfile 构建模板
e2b template build \
  -c "/root/.jupyter/start-up.sh" \
  -n "my-science-env" \
  -d ./my-sandbox.Dockerfile

# 查看模板列表
e2b template list

# 使用自定义模板
# Python: Sandbox(template="my-science-env", ...)
```

### 2.5 EulerFlow 中的 E2B 配置

```yaml
# config/tool/tool-code-sandbox.yaml
name: "tool-code-sandbox"
tool_command: "python"
args: ["-m", "miroflow.tool.mcp_servers.code_sandbox"]
env:
  E2B_API_KEY: "${oc.env:E2B_API_KEY}"
  LOGS_DIR: "./logs"
```

环境变量（`.env`）：
```bash
E2B_API_KEY=e2b_xxxxxxxxxxxx           # 必需
DEFAULT_TEMPLATE_ID=1av7fdjfvcparqo8efq6  # 可选
DEFAULT_TIMEOUT=600                    # 默认 10 分钟
```

---

## 3. EulerFlow 沙箱架构 — Docker vs E2B 双后端

### 3.1 统一工具契约

两个后端暴露**完全相同的 6 个 MCP 工具**，Agent prompt 和 plan 逻辑无需修改：

```
┌──────────────────────────────────────────────────────────┐
│                Agent (compute-worker)                     │
│                                                          │
│  调用: create_sandbox / run_python_code / run_command     │
│        upload_file / download_from_internet / download    │
└────────────────────────┬─────────────────────────────────┘
                         │ MCP stdio
          ┌──────────────┴──────────────┐
          ▼                             ▼
┌─── E2B Backend ───┐      ┌─── Docker Backend ───┐
│ code_sandbox.py   │      │ code_sandbox_docker.py│
│                   │      │                       │
│ Sandbox() API     │      │ docker.containers.run │
│ E2B 云 microVM    │      │ 本地容器 + Jupyter KG  │
│ 自动超时回收       │      │ Registry + Reaper     │
└───────────────────┘      └───────────────────────┘
```

### 3.2 切换后端

只需更换 Agent YAML 中的 tool 引用：

```yaml
# E2B 后端
tools:
  - config/tool/tool-code-sandbox.yaml          # ← E2B

# Docker 后端（改这一行即可）
tools:
  - config/tool/tool-code-sandbox-docker.yaml   # ← Docker
```

### 3.3 Docker 后端生命周期

```
create_sandbox(timeout=600)
  │
  ├─ docker.containers.run(image, resources, ports, labels)
  ├─ 等待 Jupyter Kernel Gateway 就绪 (GET /api, ≤30s)
  ├─ POST /api/kernels → 创建 Python3 kernel
  ├─ 写入 registry.json
  └─ 返回 sandbox_id = "sbx_<12hex>"
  │
  │ ◄── 每次工具调用刷新 expires_at ──►
  │
run_python_code(code, sandbox_id)
  │
  ├─ WebSocket ws://host:port/api/kernels/<kid>/channels
  ├─ 发送 execute_request
  ├─ 收集 stream / execute_result / display_data / error
  └─ 格式化为 E2B 兼容的 CommandResult(...) 字符串
  │
_destroy_sandbox(reason)
  │
  ├─ _archive_sandbox_artifacts()  ← 兜底归档
  ├─ container.remove(force=True)
  └─ 更新 registry.json
```

### 3.4 三层产物持久化

详见 [compute_sandbox_docker.md §3.2.1](../architecture/compute_sandbox_docker.md#321-三层产物持久化机制defence-in-depth)

```
Layer 1: Agent 主动下载 (download_file_from_sandbox_to_local)
    ↓ 如果 Agent 漏下载
Layer 2: 任务清理管线 (finally 块 → cleanup_task_sandboxes)
    ↓ 如果 finally 未执行 (SIGKILL / reaper 抢先)
Layer 3: 基础设施兜底 (_archive_sandbox_artifacts → _collect_sandbox_artifacts)
```

### 3.5 资源限制配置

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `SANDBOX_IMAGE` | `miroflow-sandbox:latest` | 沙箱镜像 |
| `SANDBOX_MEM_LIMIT` | `2g` | 内存上限 |
| `SANDBOX_CPU_COUNT` | `2` | CPU 核数 |
| `SANDBOX_PIDS_LIMIT` | `512` | 进程数上限 |
| `SANDBOX_NETWORK` | `bridge` | 网络模式 |
| `DEFAULT_TIMEOUT` | `600` | 沙箱存活时间(秒) |
| `SANDBOX_BOOT_TIMEOUT` | `30` | 启动等待超时(秒) |
| `SANDBOX_DEBUG` | `""` | 开启 ops 调试记录 |
| `SANDBOX_KEEP_ALIVE` | `""` | 保留容器不销毁(调试) |
| `SANDBOX_ARCHIVE_DIR` | 自动 | 兜底归档目录 |
| `SANDBOX_TMPFILES_DIR` | 自动 | Agent 下载文件目录 |

---

## 4. Jupyter Kernel Gateway — 容器内代码执行

### 4.1 为什么用 Kernel Gateway

Docker 沙箱需要一种方式在容器内**持久化执行 Python 代码**（变量跨调用保留），Jupyter Kernel Gateway 提供了这个能力：

```
┌─ Docker Container ──────────────────────────┐
│                                              │
│  Jupyter Kernel Gateway (port 8888)          │
│  │                                           │
│  ├── REST API: /api/kernels (创建/列出)       │
│  │                                           │
│  └── WebSocket: /api/kernels/<id>/channels   │
│      │                                       │
│      └── IPython Kernel (长生命周期)           │
│          ├── 执行 Python 代码                 │
│          ├── 变量在调用间保留                  │
│          └── 支持 matplotlib inline 输出      │
│                                              │
└──────────────────────────────────────────────┘
```

### 4.2 通信协议

```python
# 1. 创建 kernel
response = httpx.post(f"http://{host}:{port}/api/kernels")
kernel_id = response.json()["id"]

# 2. 通过 WebSocket 执行代码
import websockets

ws_url = f"ws://{host}:{port}/api/kernels/{kernel_id}/channels"
async with websockets.connect(ws_url) as ws:
    # 发送 execute_request
    msg = {
        "header": {
            "msg_id": str(uuid.uuid4()),
            "msg_type": "execute_request",
            "session": session_id,
        },
        "content": {
            "code": "import numpy as np\nprint(np.pi)",
            "silent": False,
        },
        "parent_header": {},
        "metadata": {},
    }
    await ws.send(json.dumps(msg))

    # 收集响应（多条消息）
    while True:
        reply = json.loads(await ws.recv())
        msg_type = reply["msg_type"]

        if msg_type == "stream":
            print(reply["content"]["text"])     # stdout/stderr
        elif msg_type == "execute_result":
            print(reply["content"]["data"])     # 返回值
        elif msg_type == "display_data":
            # 图表的 base64 PNG
            png_b64 = reply["content"]["data"]["image/png"]
        elif msg_type == "error":
            print(reply["content"]["traceback"])
        elif msg_type == "execute_reply":
            break  # 执行完成
```

### 4.3 容器内 Kernel Gateway 配置

通过环境变量配置（EulerFlow `Dockerfile`）：

```dockerfile
ENV KG_IP=0.0.0.0 \
    KG_PORT=8888 \
    KG_API=kernel_gateway.jupyter_websocket \
    KG_ALLOW_ORIGIN=* \
    KG_ALLOW_CREDENTIALS=true \
    KG_AUTH_TOKEN= \          # 禁用 token 认证
    KG_LIST_KERNELS=True      # 允许列出 kernels

CMD ["jupyter", "kernelgateway"]
```

---

## 5. MCP (Model Context Protocol) 工具层

### 5.1 MCP 是什么

MCP 是 Anthropic 提出的**模型-工具通信协议**，通过 stdio（标准输入/输出）让 LLM Agent 调用外部工具：

```
┌─ Agent Process ──┐    stdio     ┌─ MCP Server Process ──┐
│                  │ ◄──────────► │                        │
│  LLM Client      │   JSON-RPC   │  FastMCP("tool-xxx")  │
│  Tool Router     │              │                        │
│                  │              │  @mcp.tool()            │
│                  │              │  async def create_...() │
│                  │              │  async def run_...()    │
└──────────────────┘              └────────────────────────┘
```

### 5.2 FastMCP 工具定义

EulerFlow 使用 `fastmcp` 库定义 MCP 工具：

```python
from fastmcp import FastMCP

mcp = FastMCP("tool-code-sandbox")

@mcp.tool()
async def create_sandbox(timeout: int = 600) -> str:
    """Create a new sandbox environment."""
    # ... 创建容器/沙箱 ...
    return f"Sandbox created with sandbox_id: {sandbox_id}"

@mcp.tool()
async def run_python_code(code_block: str, sandbox_id: str) -> str:
    """Execute Python code in the sandbox."""
    # ... 通过 WebSocket 执行 ...
    return f"CommandResult(stdout='{output}', ...)"
```

### 5.3 MCP 工具注册（YAML 配置）

```yaml
# config/tool/tool-code-sandbox-docker.yaml
name: "tool-code-sandbox"          # Agent 看到的工具集名称
tool_command: "python"             # 启动命令
args: ["-m", "miroflow.tool.mcp_servers.code_sandbox_docker"]
env:
  SANDBOX_IMAGE: "miroflow-sandbox:latest"
  SANDBOX_MEM_LIMIT: "2g"
  # ...
```

### 5.4 工具权限隔离

通过 `tool_blacklist` 实现不同 Agent 看到不同工具：

```yaml
main_agent:
  tool_blacklist:
    - {server: "tool-code-sandbox", tool: "run_python_code"}
    - {server: "tool-code-sandbox", tool: "run_command"}
    # main_agent 只能 create_sandbox，不能执行代码

compute-worker:
  tool_blacklist:
    - {server: "tool-code-sandbox", tool: "create_sandbox"}
    # compute-worker 不能创建沙箱，只能用已有的
```

---

## 6. 云上 RL 训练基础

> EulerFlow 当前定位是**Agent 推理/评测框架**，不包含 RL 训练代码。
> 以下内容为独立的技术知识，帮助你理解 RL 训练与 Agent 的关系。

### 6.1 为什么 Agent 需要 RL

```
┌─ 传统 LLM 训练流程 ──────────────────────────────────────┐
│                                                          │
│  预训练 (PT)  →  监督微调 (SFT)  →  RLHF/RLEF            │
│  (海量文本)      (人工标注对话)      (强化学习对齐)         │
│                                                          │
│  新趋势：在 Agent 工具使用场景下做 RL                      │
│  SFT 教会 "怎么格式化调用"                                │
│  RL  教会 "什么时候调用什么工具" + "多步规划"               │
└──────────────────────────────────────────────────────────┘
```

### 6.2 RL 核心概念

```
         观察 state
           │
           ▼
    ┌─── Agent (LLM) ───┐
    │                    │
    │  Policy π(a|s)     │ ◄── 要优化的模型
    │                    │
    └────────┬───────────┘
             │ action (生成文本 / 调用工具)
             ▼
    ┌─── Environment ───┐
    │                    │
    │  沙箱 / 评测 harness │
    │  返回 reward        │
    │                    │
    └────────┬───────────┘
             │ reward signal
             ▼
    ┌─── Optimizer ──────┐
    │  PPO / GRPO / REINFORCE │
    │  更新 policy 参数        │
    └────────────────────┘
```

| 概念 | 在 LLM Agent 中的含义 |
|------|----------------------|
| **State** | 当前对话历史 + 工具调用结果 |
| **Action** | 下一段生成文本（可能包含工具调用） |
| **Policy** | LLM 本身（参数化的概率分布） |
| **Reward** | 任务完成度（正确率/代码执行成功/评分） |
| **Episode** | 一个完整任务从开始到提交答案 |

### 6.3 主流 RL 算法

#### PPO (Proximal Policy Optimization)

```
目标: max E[ min(r(θ) · A, clip(r(θ), 1-ε, 1+ε) · A) ]

其中:
  r(θ) = π_new(a|s) / π_old(a|s)   # 新旧策略概率比
  A = advantage                     # 优势函数
  ε = 0.2 (clip 范围)               # 防止策略更新过大
```

**特点**：稳定、不容易崩溃，InstructGPT/ChatGPT 使用的算法。

#### GRPO (Group Relative Policy Optimization)

```
对同一个 prompt 生成 G 个回复: {y_1, y_2, ..., y_G}
各自获得 reward: {r_1, r_2, ..., r_G}

归一化 advantage:
  A_i = (r_i - mean(r)) / std(r)

无需 critic model，group 内部自比较
```

**特点**：DeepSeek-R1 使用的算法。去掉了 critic/value model，训练成本降低约 50%。

#### REINFORCE with Baseline

最简单的策略梯度：

```
∇J(θ) = E[ (R - b) · ∇log π(a|s; θ) ]

b = baseline (通常是 R 的滑动平均)
```

### 6.4 典型训练架构

```
┌─ 训练集群 (GPU Nodes) ─────────────────────────────┐
│                                                     │
│  ┌─ Actor (采样) ──────────────┐                    │
│  │  vLLM / SGLang               │                   │
│  │  批量生成 Agent 轨迹           │                   │
│  │  多卡张量并行 (TP)             │                   │
│  └──────────────┬──────────────┘                    │
│                 │ trajectories                      │
│                 ▼                                    │
│  ┌─ Environment (Sandbox) ─────┐                    │
│  │  E2B / Docker containers     │                   │
│  │  并行执行代码、计算 reward     │                   │
│  │  (EulerFlow 沙箱可复用于此)    │                   │
│  └──────────────┬──────────────┘                    │
│                 │ rewards                           │
│                 ▼                                    │
│  ┌─ Learner (优化) ────────────┐                    │
│  │  DeepSpeed / FSDP            │                   │
│  │  PPO / GRPO 更新策略           │                   │
│  │  多卡数据并行 (DP) + ZeRO      │                   │
│  └─────────────────────────────┘                    │
│                                                     │
│  ┌─ Reward Model (可选) ───────┐                    │
│  │  打分模型 / 规则奖励           │                   │
│  └─────────────────────────────┘                    │
└─────────────────────────────────────────────────────┘
```

### 6.5 沙箱 RL 框架全景 — 按与 EulerFlow 相似度排序

#### 第一梯队：和 EulerFlow 最像，优先看

##### ① Dressage（2026.06 开源，最推荐）

> [github.com/Accio-Lab/Dressage](https://github.com/Accio-Lab/Dressage)

**几乎就是「EulerFlow + RL 训练」的形态**。基于 [slime](https://github.com/THUDM/slime) 构建。

| 维度 | EulerFlow | Dressage |
|------|-----------|----------|
| 沙箱 | Docker / E2B 双后端 | 本地 bubblewrap / E2B 双后端 |
| Agent 类型 | 白盒 Python 工具循环 | 白盒 + 黑盒 HTTP Agent（opencode/openclaw） |
| 工具调用 | MCP stdio | Proxy 统一接口 |
| 评测 | eval_batch harness | 内置 reward 评估 |
| RL 训练 | **无** | GRPO/PPO via slime |
| 调度 | ProcessPoolExecutor 并发 | sync / fully-async / partial-async 三模式 |

**关键设计**：

- **Proxy-to-Paddock 架构**：Agent 语义（工具调用）与执行放置（本地/E2B）解耦，一个 env 变量切换
- **whitebox_agent vs blackbox_dispatch**：白盒走 Python 工具循环（类似 EulerFlow MCP），黑盒走 HTTP 委托
- **prompt-equal sample conversion**：轨迹转为 RL 训练数据时保证 prompt 对齐
- **pluggable reward registry**：reward 函数可注册，类似 EulerFlow 的 verifier

**重点看**：如何把 Agent 工具调用轨迹（沙箱执行 + 多步交互）转化为 RL 训练数据。

---

##### ② veRL + Agentic RL（字节跳动，训练基座）

> [github.com/verl-project/verl](https://github.com/verl-project/verl) |
> [Agentic RL 文档](https://verl.readthedocs.io/en/latest/start/agentic_rl.html) |
> [Sandbox Fusion 集成](https://verl.readthedocs.io/en/latest/examples/sandbox_fusion_example.html)

**2025-2026 开源 RL 训练的事实标准**，Agent-R1 等多个上层框架基于它构建。

核心特性：

- **HybridEngine**：Actor（推理）和 Learner（训练）共享 GPU 权重，零拷贝切换
- **多轮 tool calling**：`examples/tutorial/agent_loop_get_started/` 支持多步工具交互
- **token-in-token-out**：训练时 token 和推理时严格一致（很多框架忽略的坑 — 空格 token 化不可逆）
- **Sandbox Fusion**：可对接外部沙箱执行环境
- **算法支持**：GRPO / PPO / RLOO / REINFORCE++ / PRIME / DAPO / DrGRPO 等

```yaml
# veRL GRPO 训练关键参数
actor_rollout_ref:
  rollout:
    n: 8                     # 每 prompt 采样 8 个 rollout（GRPO 需 ≥2）
  actor:
    ppo_mini_batch_size: 128  # 全局 mini-batch
    ppo_epochs: 1             # 内循环 epoch
    clip_ratio: 0.2           # PPO clip
    loss_agg_mode: token-mean # 推荐（原 GRPO 用 seq-mean-token-mean，长 CoT 不稳定）
algorithm:
  adv_estimator: grpo         # 使用 GRPO 优势估计
```

**重点看**：`examples/grpo_trainer/` 跑通一个 GRPO 训练，`examples/tutorial/agent_loop_get_started/` 理解多轮工具调用。

---

##### ③ ARES（Martian AI，coding agent 专用）

> [withmartian.com/post/ares](https://withmartian.com/post/ares-open-source-infrastructure-for-online-rl-on-coding-agents)

**专为 coding agent 设计的 online RL 框架**，最接近 EulerFlow「沙箱执行代码 → 计算 reward」场景。

- **asyncio 原生**：和 EulerFlow `code_sandbox_docker.py` 设计理念一样（I/O 密集不阻塞）
- **Gym-like 接口**：环境处理沙箱隔离 + 任务设置，训练代码只看 observation/action
- **高吞吐并行 rollout**：SWE-Bench Verified 在 ~20 分钟内完成全部评估
- **自带数万可验证编程任务**

**重点看**：异步 rollout 架构设计，对比 EulerFlow `ProcessPoolExecutor` 并发评测的异同。

---

#### 第二梯队：重要参考

##### ④ AgentGym-RL（ICLR 2026 Oral）

> [github.com/WooooDyy/AgentGym-RL](https://github.com/WooooDyy/AgentGym-RL) |
> [论文 arXiv:2509.08755](https://arxiv.org/abs/2509.08755)

**学术界最完整的 Agent RL 框架**，7B 模型训练后匹敌 o3 / Gemini-2.5-Pro。

- **三模块解耦**：Environment / Agent / Training（和 EulerFlow 的 harness 分层思想一致）
- **ScalingInter-RL**：从短 horizon 渐进到长 horizon 的训练策略
  - 先在简单短任务上 RL → 建立基础策略
  - 渐进扩展到长 horizon → 避免长轨迹训练崩溃
  - **对 EulerFlow 的启示**：科研任务（化学/生物计算）是典型的长 horizon 任务
- **27 个环境**：web 导航、deep search、数字游戏、embodied、科学任务
- **支持 PPO / GRPO / RLOO / REINFORCE++**

**重点看**：论文 §4 ScalingInter-RL 方法论 + §5 实验中的 ablation。

---

##### ⑤ Orchard（2026.05，SWE-bench SOTA 67.5%）

> [论文 arXiv:2605.15040](https://ar5iv.labs.arxiv.org/html/2605.15040)

值得看的训练策略（而非框架本身）：

- **Credit-assignment SFT**：从**失败轨迹**中提取有用片段做 SFT
  - 对 EulerFlow 的启示：eval_batch 中失败的任务轨迹也有训练价值
  - 使用 retrospective value estimation 标注哪些步骤是有价值的
- **BAR (Balanced Adaptive Rollout)**：自适应分配 rollout 资源
  - 简单任务少采样，困难任务多采样
  - 解决 sparse reward 问题
- **两阶段**：SFT（107K 轨迹蒸馏） → RL（环境在线交互）
- Qwen3-30B-A3B → SWE-bench Verified 64.3%(SFT) / 67.5%(SFT+RL)

**重点看**：如何从 EulerFlow 已有的 eval_batch 轨迹（含失败）中最大化提取训练价值。

---

#### 第三梯队：特定技术点

##### ⑥ SWE-MiniSandbox（轻量沙箱替代 Docker）

> [github.com/lblankl/SWE-MiniSandbox](https://github.com/lblankl/SWE-MiniSandbox) |
> [论文 arXiv:2602.11210](https://arxiv.org/abs/2602.11210)

核心创新：用 Linux namespace + chroot 代替 Docker 容器。

| 指标 | Docker 方案 | MiniSandbox |
|------|-------------|-------------|
| 磁盘占用 | 100% | ~5% |
| 启动时间 | 100% | ~25% |
| 隔离强度 | 完整容器 | namespace + venv |
| 适用场景 | 通用 | SWE-agent RL 大规模训练 |

兼容 SWE-Rex、SWE-agent、SkyRL 生态。思考「EulerFlow 沙箱能否在 RL 训练场景更轻量」时参考。

---

##### ⑦ SWE-World（完全无 Docker 的 execution-free RL）

> [论文 arXiv:2602.03419](https://arxiv.org/html/2602.03419v1)

极端方案：用 **LLM 模拟沙箱执行结果**，完全去掉物理环境。

- SWT (SWE-World Transition)：32B 模型预测 step-level 执行反馈
- SWR (SWE-World Reward)：32B 模型预测 terminal reward
- 结果：Docker-free 训练的模型 54.8%，**优于** Docker-based 训练 46.2%

**启示**：当沙箱执行成本过高时（EulerFlow 科研任务单次可能 10+ 分钟），可以考虑用 LLM surrogate 加速 RL rollout。

---

##### ⑧ OpenRLHF（通用 RLHF 参考实现）

> [github.com/OpenRLHF/OpenRLHF](https://github.com/OpenRLHF/OpenRLHF)

如果需要理解 PPO 训练循环的**完整四模型架构**（Actor-Critic-Reward-Reference），从这里入手最清晰。也支持 GRPO 和 Agent 多轮执行。

---

##### ⑨ 其他值得关注

| 项目 | 说明 | 链接 |
|------|------|------|
| **Agent-R1** | 基于 veRL，step-level MDP + process reward | 搜索 Agent-R1 github |
| **Agent-Lightning** | 兼容 LangChain/AutoGen/CrewAI 的 RL 训练封装 | 搜索 Agent-Lightning |
| **verl-tool** | veRL 的 agentic tool-use 扩展，异步 rollout 消除同步瓶颈 | verl-project 下 |
| **TRL** | HuggingFace 出品，PPO/DPO/SFT 一体化，适合小规模实验 | [github.com/huggingface/trl](https://github.com/huggingface/trl) |
| **DeepSpeed-Chat** | 微软出品，3 阶段（SFT→RM→RLHF） | DeepSpeed 仓库子项目 |

---

### 6.6 框架对比总览

```
                    ┌────────────────────────────────────────────────────┐
                    │           沙箱 RL 训练框架图谱                      │
                    └────────────────────────────────────────────────────┘

    ┌─ 训练基座层 ────────────────────────────────────────────────────────┐
    │  veRL (GRPO/PPO/RLOO)    OpenRLHF    TRL    DeepSpeed-Chat        │
    └──────────────────────────┬─────────────────────────────────────────┘
                               │ 构建于
    ┌─ Agent RL 层 ────────────┼─────────────────────────────────────────┐
    │                          ▼                                         │
    │  Dressage     AgentGym-RL     Agent-R1     Agent-Lightning        │
    │  (E2B+bwrap)  (27 环境)        (step MDP)   (LangChain 兼容)       │
    └──────────────────────────┬─────────────────────────────────────────┘
                               │ 调用
    ┌─ 沙箱环境层 ─────────────┼─────────────────────────────────────────┐
    │                          ▼                                         │
    │  Docker         E2B         bubblewrap      namespace+chroot      │
    │  (EulerFlow)    (EulerFlow) (Dressage)      (SWE-MiniSandbox)     │
    │                                                                    │
    │  SWE-World (LLM surrogate, 无物理沙箱)                             │
    └────────────────────────────────────────────────────────────────────┘

    EulerFlow 当前覆盖:  沙箱环境层 (Docker + E2B) + 推理评测
    如果做 RL:           接入 Agent RL 层 (推荐 Dressage / veRL) 复用沙箱
```

### 6.7 推荐学习路线

```
Week 1: 理解架构（和 EulerFlow 对比着看）
  ① Dressage README + 架构图               ← 和你最像
  ② veRL Agentic RL 文档                    ← 训练基座

Week 2: 深入算法
  ③ veRL GRPO example (跑通一个训练)         ← 动手
  ④ AgentGym-RL 论文 (ScalingInter-RL)      ← 长 horizon 训练方法

Week 3: 工程实践
  ⑤ ARES blog + 代码                        ← async rollout 设计
  ⑥ Orchard 论文                             ← 训练数据策略(失败轨迹利用)

Week 4: 拓展视野
  ⑦ SWE-MiniSandbox / SWE-World             ← 轻量/无沙箱替代
  ⑧ RL for LLMs in 2026 综述                ← 全景图
     https://shivu-agr.medium.com/rl-for-llms-in-2026

如果时间有限只看一个: Dressage — 它就是「EulerFlow + RL 训练层」
```

### 6.8 云上 GPU 资源

| 平台 | GPU 类型 | 适用场景 | 参考价格 |
|------|----------|----------|----------|
| AWS (SageMaker / EC2) | A100/H100 | 大规模训练，p4d/p5 实例 | ~$32/h (p4d.24xlarge 8×A100) |
| GCP (Vertex AI) | A100/H100/TPU v5 | TPU 训练，Vertex 托管 | ~$30/h (a2-highgpu-8g) |
| Azure (ML Studio) | A100/H100 | DeepSpeed 原生支持好 | ~$30/h (ND96asr_v4) |
| Lambda Cloud | A100/H100 | 按需 GPU，价格实惠 | ~$1.1/h/GPU (A100) |
| RunPod / Vast.ai | 多种 | 社区 GPU，最便宜 | ~$0.8-1.5/h/GPU |
| 国内：AutoDL / 智星云 | A100/A800 | 国内网络友好 | ¥5-8/h/GPU |

### 6.9 EulerFlow 与 RL 的关系

```
         EulerFlow 定位                    RL 训练定位
         ─────────────                    ────────────
┌──────────────────────┐         ┌──────────────────────┐
│  推理时 Agent 框架    │         │  训练时优化框架       │
│                      │         │                      │
│  给定模型 → 评测能力   │    ◄──  │  优化模型 → 提升能力   │
│  沙箱执行代码          │   复用  │  沙箱计算 reward      │
│  多工具编排            │  沙箱?  │  轨迹采样             │
│  Benchmark harness    │         │  PPO/GRPO 更新        │
└──────────────────────┘         └──────────────────────┘

EulerFlow 的沙箱 (Docker/E2B) 可以作为 RL 训练中
Environment 的一部分，为 Agent 轨迹提供代码执行和 reward 信号。
```

### 6.10 如果要在 EulerFlow 基础上做 RL 训练

概念性路线图（未实现）：

```
1. 数据收集
   └─ 用 run_eval_batch.py 批量生成 Agent 轨迹
   └─ 轨迹格式: traces/*.json (已有)
   └─ 含失败轨迹 → Orchard credit-assignment SFT 可提取价值

2. Reward 设计
   └─ 任务完成度: verifier / rubric 评分 (已有 benchmark)
   └─ 工具使用效率: 调用次数、冗余检测
   └─ 代码正确性: 沙箱执行结果
   └─ process reward: step-level 奖励 (参考 Agent-R1)

3. 策略优化（推荐方案）
   └─ 方案 A: Dressage (最少改动，直接复用 E2B 后端)
   └─ 方案 B: veRL + 自定义 Agent loop (最灵活，支持 GRPO)
   └─ 方案 C: AgentGym-RL (学术复现，ScalingInter-RL)
   └─ Actor: vLLM / SGLang 高效采样
   └─ Environment: 复用 EulerFlow Docker/E2B 沙箱
   └─ Learner: DeepSpeed ZeRO-3 / FSDP 多卡更新

4. 长 horizon 训练策略
   └─ 科研任务轨迹长 → ScalingInter-RL 渐进式
   └─ 沙箱执行慢 → 考虑 SWE-World surrogate 加速 rollout
   └─ sparse reward → BAR 自适应 rollout 分配

5. 评估闭环
   └─ 优化后模型 → 再跑 eval_batch → 对比得分提升
   └─ AB 分析: docs/experiments/ab_analysis_guide.md
```

---

## 7. 附录：EulerFlow 现有文档索引

### 架构文档 (`docs/architecture/`)

| 文件 | 内容 |
|------|------|
| `harness_overview.md` | 7 层 harness 架构总览 |
| `harness.md` | harness 详细设计 |
| `deep_research.md` | Deep Research 多 Agent 编排 |
| `compute_sandbox_e2b.md` | E2B 沙箱设计 |
| `compute_sandbox_docker.md` | Docker 沙箱设计（含三层产物持久化） |
| `trace_format.md` | 轨迹格式规范 |
| `webapp.md` | Web 应用架构 |

### 设计文档 (`docs/design/`)

| 文件 | 内容 |
|------|------|
| `run_output_layout.md` | 输出目录结构设计 |
| `mcp_session_pool.md` | MCP 会话池设计 |
| `concurrent_tool_calls.md` | 并发工具调用 |
| `harness_optimization_directions.md` | harness 优化方向 |

### 实验文档 (`docs/experiments/`)

| 文件 | 内容 |
|------|------|
| `eval_batch.md` | 批量评测使用指南 + 额度保护 + 产物持久化 |
| `ab_analysis_guide.md` | A/B 分析指南 |

### E2B 专题 (`docs/mkdocs/docs/`)

| 文件 | 内容 |
|------|------|
| `e2b_advanced_features.md` | E2B 模板构建、本地部署指南 |
| `all_about_agents.md` | Agent 论文综述（含 RL 相关） |

### 推荐阅读顺序

```
入门 → docs/mkdocs/docs/quickstart.md
       docs/mkdocs/docs/core_concepts.md
       docs/mkdocs/docs/yaml_config.md

沙箱 → docs/architecture/compute_sandbox_docker.md  ★
       docs/architecture/compute_sandbox_e2b.md
       docs/mkdocs/docs/e2b_advanced_features.md
       docker/sandbox/Dockerfile

架构 → docs/architecture/harness_overview.md
       docs/architecture/deep_research.md

评测 → docs/experiments/eval_batch.md
       docs/mkdocs/docs/evaluation_overview.md
```
