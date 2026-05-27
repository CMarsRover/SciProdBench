# MCP Session Pool — 长连接改造设计

> 状态：**方案 A（超时兜底）已完成**，**方案 C（长连接，根治）已完成集成，默认关闭（`MCP_USE_SESSION_POOL=0`）**
> 分支：`optimize/harness-v5`
> 关联文档：[../architecture/compute_sandbox_docker.md](../architecture/compute_sandbox_docker.md)

---

## 一、背景：Compute Sandbox + Docker 的偶发卡死

agent 跑题时偶发卡死现象（每 3-4 次跑 1 次）：
- worker LLM 已返回 tool_call，但 `[Turn N] Tool calls (...)` 后**完全静默几分钟**
- task_*.json 的 `step_logs` 停在某个 `GPT5OpenAIClient.create_message` span_end 上，**之后没有 `ToolManager().execute_tool_call` 的 span_start**
- 容器内 jupyter kernel `execution_state: idle`，文件系统正常
- 主进程 + 一个 anaconda python 子进程（MCP server）都还活着，但 stdio 不动

**根因**（见 [miroflow/tool/manager.py:387-441](../miroflow/tool/manager.py#L387)）：

```python
async with stdio_client(...) as (read, write):
    async with ClientSession(read, write, ...) as session:
        await session.initialize()       # ← 无超时
        tool_result = await session.call_tool(...)  # ← 无超时
```

**每次工具调用都重新 spawn MCP server 子进程 + initialize + call + 退出**（per-call 短连接）。死锁窗口出现在 spawn / handshake / call_tool / close 四个点上，每次工具调用都赌一次。

副作用：
- reaper task（`code_sandbox_docker.py:_reaper_loop`）跟 MCP server 进程同生共死，每次工具调用只活几秒，根本没机会跑 30s 的 polling 周期
- `_adopt_orphan_containers` 每次工具调用都跑一遍，扫所有 docker container，开销不小

---

## 二、方案 A：MCP wall-clock 超时兜底（已完成）

**修改**：[miroflow/tool/manager.py](../miroflow/tool/manager.py)
- 顶部加 `INIT_TIMEOUT_S = float(os.environ.get("MCP_INIT_TIMEOUT", "30"))`
- 顶部加 `CALL_TIMEOUT_S = float(os.environ.get("MCP_CALL_TIMEOUT", "240"))`
- **6 处** `session.initialize()` 包 `asyncio.wait_for(..., timeout=INIT_TIMEOUT_S)`
- **2 处** `session.call_tool(...)` 包 `asyncio.wait_for(..., timeout=CALL_TIMEOUT_S)`（stdio + sse 各一）
- **2 处** 新增 `except asyncio.TimeoutError` 分支，返回 LLM 友好错误：
  ```
  Tool execution timed out after 240s. The MCP server may have stalled.
  You can retry, or break the work into smaller calls.
  ```

**效果**：偶发卡死最多 240s 弹回错误，LLM 自动重试或换路径。

---

## 三、同期修复（P0/P2）

### P0-1：任务级 sandbox cleanup

**问题**：任务结束后 sandbox 容器和 registry.json 永久残留（reaper 失活）。
**修复**：新文件 `miroflow/utils/sandbox_cleanup.py`，加任务级 cleanup，把 docker reaper 的责任搬到 host 端。
- `cleanup_task_sandboxes(plan_file, output_dir, report_path, registry_path)`
- 步骤：从 `registry.json` + `plan.json` 抽 sandbox_ids → `docker cp /home/user/task_*/.` 到 `<output_dir>/artifacts/` → 重写 report 里的 `[artifact:...]` → `docker rm -f` → 清 registry

集成点：[scripts/run_single_task.py:89-181](../scripts/run_single_task.py#L89-L181)，包了 `try/finally`，cleanup 在 `save_task_report` **之后**调，这样能改 report。

### P0-2：Artifact 落盘 + 引用重写

**修复**（在 P0-1 的 cleanup 管线里）：
- `[artifact:/home/user/task_0/x.png]` → `![x.png](artifacts/task_0/x.png)`（图片）
- `[artifact:/home/user/task_0/x.csv]` → `[x.csv](artifacts/task_0/x.csv)`（其他）

正则：
- `_ARTIFACT_BACKTICK_RE = re.compile(r"`\[artifact:([^\]]+)\]`")` — 先匹配
- `_ARTIFACT_BARE_RE = re.compile(r"\[artifact:([^\]]+)\]")` — fallback

### P2-1：LaTeX 公式 → KaTeX 兼容

**修复**：[config/prompts/prompt_compute_worker.yaml](../config/prompts/prompt_compute_worker.yaml)，新增 "Formatting Conventions" 段：
- 禁用 `\[...\]` / `\(...\)` / `\begin{equation}`
- 强制 `$$display$$` / `$inline$`

### P2-2：Main agent 收尾父任务

**修复**：[config/prompts/prompt_outer_deep_research_compute.yaml](../config/prompts/prompt_outer_deep_research_compute.yaml)，Part B 明确加一句：
> "This means the top-level item you delegated, not just sub-items the worker added underneath it. A compute worker only manages its own sub-items (`0.0`, `0.1`, ...); it can never close the parent (`0`) you handed it."

---

## 四、方案 C：长连接根治（代码已落地，待灰度验证）

### 设计

把 stdio per-call 短连接改成 **ToolManager 实例级长连接**。每个 server 在 ToolManager 生命周期内只 spawn 一次，所有工具调用共享同一会话。

### 新文件：`miroflow/tool/session_pool.py`

```python
class MCPSessionPool:
    """One ClientSession per server, reused across all tool calls.

    Sessions are lazily spawned on first use and kept open in an AsyncExitStack
    until close() is called. MCP stdio is request/reply single-stream — so each
    server has its own asyncio.Lock to serialize concurrent callers.
    """

    def __init__(self) -> None:
        self._exit_stack = AsyncExitStack()
        self._sessions: dict[str, ClientSession] = {}
        self._server_locks: dict[str, asyncio.Lock] = {}
        self._spawn_lock = asyncio.Lock()
        self._entered = False
        self._closed = False

    async def __aenter__(self) -> "MCPSessionPool":
        if not self._entered:
            await self._exit_stack.__aenter__()
            self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def _ensure_entered(self) -> None:
        """Lazily enter the exit stack so the pool can be used without ``async with``."""
        if self._closed:
            raise RuntimeError("MCPSessionPool is closed")
        if not self._entered:
            await self._exit_stack.__aenter__()
            self._entered = True

    async def get_session(self, server_name: str, server_params: Any) -> ClientSession:
        await self._ensure_entered()
        if server_name in self._sessions:
            return self._sessions[server_name]
        async with self._spawn_lock:
            if server_name in self._sessions:
                return self._sessions[server_name]
            session = await self._open(server_params)
            self._sessions[server_name] = session
            self._server_locks[server_name] = asyncio.Lock()
            return session

    async def call_tool(self, server_name, server_params, tool_name, arguments):
        session = await self.get_session(server_name, server_params)
        async with self._server_locks[server_name]:
            return await asyncio.wait_for(
                session.call_tool(tool_name, arguments=arguments),
                timeout=CALL_TIMEOUT_S,
            )

    async def list_tools(self, server_name: str, server_params: Any) -> Any:
        """List tools on a server using the long-lived session."""
        session = await self.get_session(server_name, server_params)
        async with self._server_locks[server_name]:
            return await asyncio.wait_for(
                session.list_tools(),
                timeout=INIT_TIMEOUT_S,
            )

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._sessions.clear()
        self._server_locks.clear()
        if not self._entered:
            return
        try:
            await self._exit_stack.aclose()
        except Exception as exc:
            logger.warning("MCPSessionPool: error while closing sessions: %s", exc)
        finally:
            self._entered = False
```

### 集成到 ToolManager

- `__init__` 持有 `self._session_pool = MCPSessionPool()`
- `execute_tool_call` 的 stdio/sse 分支改为通过 pool 路由
- `get_all_tool_definitions` 和 `_find_servers_with_tool` 的 `list_tools` 用法也改用 pool
- 加 `aclose()` 方法级联关闭

### Agent 接入

```python
# miroflow/agents/base.py
async def aclose(self) -> None:
    if self.tool_manager is not None:
        await self.tool_manager.aclose()
```

接入点：
- `scripts/run_single_task.py` 在 finally 中 `asyncio.run(agent.aclose())`
- `miroflow/benchmark/task_runner.py::_task_worker` 在 finally 中 `loop.run_until_complete(agent.aclose())`
- `web_app/core/task_executor.py` 在 finally 中 `await agent.aclose()`

### 灰度策略

加环境变量开关，**默认走旧路径**：

```python
USE_SESSION_POOL = os.environ.get("MCP_USE_SESSION_POOL", "0") == "1"
```

灰度顺序：
1. 默认关：`MCP_USE_SESSION_POOL=0` → 行为不变，跑现有测试确认无回归
2. 题 A 开启：跑题 A → 验证 stdio 长连接没破坏简单任务
3. 题 B 开启：重跑题 B 2-3 次 → 验证 (a) 启动开销下降 (b) 不再卡死
4. 稳定一周后，删除短连接 fallback 路径

### 关键设计决策

| 决策 | 理由 |
|------|------|
| 每 server 一把 lock | MCP stdio 是 request/reply 单工流，**同 session 不能并发**，响应会交错读乱 |
| AsyncExitStack 管理 | stdio_client + ClientSession 的 `__aexit__` 顺序由 stack 保证 |
| 不做自动重连 | 首版让 LLM 看到 timeout 自然重试。dead-detect + 重连留 v2 |
| 双保险：长连接 + 超时 | 方案 A 的 wait_for 保留，长连接也可能 call_tool 卡（概率低） |

### 已完成的单测

`tests/tool/test_session_pool.py`（8 个）：spawn 唯一性、per-server lock、init/call timeout、idempotent close、closed-after-call 拒绝，全过。既有 `tests/tool/test_parallel_tool_execution.py` 7 个无回归。

### 风险

| 风险 | 状态 |
|------|------|
| ToolManager.aclose 没被调 → MCP server 进程残留 | 用 atexit hook 兜底 |
| 同 server 并发被串行化 | 现有 workload 几乎不触发（不同 turn 间天然串行） |
| Session 中途崩 → dead session 残留 | v2 必须修：dead-detect + 重连 |

**回滚**：`$env:MCP_USE_SESSION_POOL = "0"`（灰度策略保留旧路径）。

---

## 五、回归验证命令

### 题 B（完整链路）

```powershell
# 跑前确认无孤儿
docker ps --filter label=miroflow.sandbox=1

# 开方案 C（灰度验证时）
$env:MCP_USE_SESSION_POOL = "1"

uv run python scripts/run_single_task.py `
  --config-path config/agent_multi_deep_research_compute_docker.yaml `
  --output-dir logs/single_task_tests_docker `
  --task-question "下载 https://raw.githubusercontent.com/datasets/co2-fossil-by-nation/master/data/fossil-fuel-co2-emissions-by-nation.csv 这份 CSV; 用 pandas 计算 China 和 USA 在 2000-2014 年的 CO2 年均增长率 (CAGR), 给出两国对比表; 并画一张两国排放量年度对比折线图保存为 PNG, 在报告 Artifacts 段引用图片路径。"
```

### 成功信号

| 信号 | 验证方法 |
|------|---------|
| sandbox 容器被回收 | `docker ps --filter label=miroflow.sandbox=1` → 空 |
| registry.json 清空 | `cat logs/sandboxes/registry.json` → `{}` |
| artifact 落到本地 | `ls logs/.../artifacts/task_0/` → 含 PNG/CSV |
| 报告里 PNG 显示 | `report_*.md` 含 `![...](artifacts/task_0/...)` |
| plan.json 顶层 done | 所有 status 都是 `done` |
| CAGR 公式渲染 | 报告里公式用 `$$...$$` 不是 `\[...\]` |
| 不再卡死 | 任务 3-5 分钟内完成，无 240s+ 静默期 |
| 启动开销下降（方案 C 验证） | task json 里相邻 `execute_tool_call` span 间隔从 ~500ms 降到 ~50ms |

完成验收标准：题 B 连跑 5 次，0 次卡死，全部正常完成。

---

## 六、文件清单

```
EulerFlow/
├── miroflow/
│   ├── tool/
│   │   ├── manager.py              # 方案 A 已改；方案 C 需继续改
│   │   ├── session_pool.py         # 方案 C 新文件（已落地）
│   │   └── mcp_servers/
│   │       └── code_sandbox_docker.py  # reaper 失活在这，方案 C 完成后 reaper 才能跑
│   ├── utils/
│   │   └── sandbox_cleanup.py      # P0 cleanup，已完成
│   └── agents/
│       └── base.py                 # 方案 C aclose 已完成
├── config/prompts/
│   ├── prompt_compute_worker.yaml          # P2-1 已改
│   └── prompt_outer_deep_research_compute.yaml  # P2-2 已改
├── scripts/
│   └── run_single_task.py          # P0 加了 try/finally + cleanup
└── tests/tool/
    └── test_session_pool.py        # 方案 C 单测（8个，已通过）
```
