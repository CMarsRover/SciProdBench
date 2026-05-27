# Handoff — MCP Session Pool 根治改造

> 状态:**方案 A(超时兜底)已完成**,**方案 C(长连接,根治)代码改造完成,待灰度验证**
> 项目:`d:\science\github\Deep-Research-Analysis-Agent\EulerFlow`
> 分支:`optimize/harness-v5`
> 上一轮验证用例:`logs/single_task_tests_docker/single_task_63524acc-e565-4c13-8340-6776070f0b2f_20260525_141215/`(题 B,CO2 CSV + 中美 CAGR + PNG)

---

## 一、背景:Compute Sandbox + Docker 的偶发卡死

参考文档:`docs/deep_research_compute_sandbox_docker.md`(产品/架构)。

agent 跑题时偶发卡死现象(每 3-4 次跑 1 次):
- worker LLM 已返回 tool_call,但 `[Turn N] Tool calls (...)` 后**完全静默几分钟**
- task_*.json 的 `step_logs` 停在某个 `GPT5OpenAIClient.create_message` span_end 上,**之后没有 `ToolManager().execute_tool_call` 的 span_start**
- 容器内 jupyter kernel `execution_state: idle`,文件系统正常
- 主进程 + 一个 anaconda python 子进程(MCP server)都还活着,但 stdio 不动

**根因**(见 [miroflow/tool/manager.py:387-441](../miroflow/tool/manager.py#L387)):

```python
async with stdio_client(...) as (read, write):
    async with ClientSession(read, write, ...) as session:
        await session.initialize()       # ← 无超时
        tool_result = await session.call_tool(...)  # ← 无超时
```

**每次工具调用都重新 spawn MCP server 子进程 + initialize + call + 退出**(per-call 短连接)。死锁窗口出现在 spawn / handshake / call_tool / close 四个点上,每次工具调用都赌一次。

副作用:
- reaper task(`code_sandbox_docker.py:_reaper_loop`)跟 MCP server 进程同生共死,每次工具调用只活几秒,根本没机会跑 30s 的 polling 周期
- `_adopt_orphan_containers` 每次工具调用都跑一遍,扫所有 docker container,开销不小

---

## 二、已完成的修复(P0/P2 + 方案 A)

### P0-1:任务级 sandbox cleanup

**问题**:任务结束后 sandbox 容器和 registry.json 永久残留(reaper 失活)。
**修复**:加任务级 cleanup,把 docker reaper 的责任搬到 host 端。

新文件:`miroflow/utils/sandbox_cleanup.py`
- `cleanup_task_sandboxes(plan_file, output_dir, report_path, registry_path)`
- 步骤:从 `registry.json` + `plan.json` 抽 sandbox_ids → `docker cp /home/user/task_*/.` 到 `<output_dir>/artifacts/` → 重写 report 里的 `[artifact:...]` → `docker rm -f` → 清 registry
- **注意**:用户后续手改成"registry.json 是 source of truth, plan.json 是 fallback"(见文件 docstring)

集成点:[scripts/run_single_task.py:89-181](../scripts/run_single_task.py#L89-L181)
- 包了 `try/finally`,finally 块调 cleanup
- 顺序:`asyncio.run(_run_single_task)` → print/billing/save_task_report → finally → cleanup
- cleanup 在 save_task_report **之后**调,这样能改 report

### P0-2:Artifact 落盘 + 引用重写

**问题**:报告里的 `[artifact:/home/user/task_0/x.png]` 是沙盒内部路径,host 上不存在;一旦 sandbox 被回收,文件永久丢失。

**修复**(在 P0-1 的 cleanup 管线里):
- `[artifact:/home/user/task_0/x.png]` → `![x.png](artifacts/task_0/x.png)`(图片)
- `[artifact:/home/user/task_0/x.csv]` → `[x.csv](artifacts/task_0/x.csv)`(其他)
- 反引号包裹形态(`\`[artifact:...]\``)也吃掉

正则:
- `_ARTIFACT_BACKTICK_RE = re.compile(r"`\[artifact:([^\]]+)\]`")` — 先匹配
- `_ARTIFACT_BARE_RE = re.compile(r"\[artifact:([^\]]+)\]")` — fallback

### P2-1:LaTeX 公式 → KaTeX 兼容

**问题**:worker 生成的 CAGR 公式用 `\[...\]`,GitHub markdown 不渲染。

**修复**:[config/prompts/prompt_compute_worker.yaml:60-67](../config/prompts/prompt_compute_worker.yaml#L60)
- 新增 "Formatting Conventions" 段
- 禁用 `\[...\]` / `\(...\)` / `\begin{equation}`
- 强制 `$$display$$` / `$inline$`
- 顺便说明:`[artifact:...]` 占位符会被自动重写,worker 不要加额外反引号

### P2-2:Main agent 收尾父任务

**问题**:plan.json 里顶层 task `0` 子任务全 done 但父任务还在 `in_progress`(worker 只管子任务,不会动 main agent 创建的父任务)。

**修复**:[config/prompts/prompt_outer_deep_research_compute.yaml:181-183](../config/prompts/prompt_outer_deep_research_compute.yaml#L181)
- 在 Part B "Always update every item delegated" 后明确加一句:
- "**This means the top-level item you delegated**, not just sub-items the worker added underneath it. A compute worker only manages its own sub-items (`0.0`, `0.1`, ...); it can never close the parent (`0`) you handed it."

### 方案 A:MCP wall-clock 超时兜底

**问题**:stdio MCP per-call 短连接偶发死锁,无超时直接挂几分钟。

**修复**:[miroflow/tool/manager.py](../miroflow/tool/manager.py)
- 顶部加 `INIT_TIMEOUT_S = float(os.environ.get("MCP_INIT_TIMEOUT", "30"))`
- 顶部加 `CALL_TIMEOUT_S = float(os.environ.get("MCP_CALL_TIMEOUT", "240"))`
- **6 处** `session.initialize()` 包 `asyncio.wait_for(..., timeout=INIT_TIMEOUT_S)`
- **2 处** `session.call_tool(...)` 包 `asyncio.wait_for(..., timeout=CALL_TIMEOUT_S)`(stdio + sse 各一)
- **2 处** 新增 `except asyncio.TimeoutError` 分支,返回 LLM 友好错误:
  ```
  Tool execution timed out after 240s. The MCP server may have stalled.
  You can retry, or break the work into smaller calls.
  ```

效果:偶发卡死最多 240s 弹回错误,LLM 自动重试或换路径。

---

## 三、未完成的方案 C:长连接根治

> **更新 (2026-05-25)**:代码改造与单测已落地,**待灰度验证**。
> - 新增 `miroflow/tool/session_pool.py`(`MCPSessionPool`,长连接 + 每 server 一把 lock + AsyncExitStack)
> - `miroflow/tool/manager.py` 改造:
>   - 顶部加 `USE_SESSION_POOL` 环境开关(`MCP_USE_SESSION_POOL=1` 启用;**默认关**)
>   - `__init__` 持有 `self._session_pool`(关时为 None)
>   - 新增 `_invoke_tool` / `_list_tools_for_server`(双路径分派,pool 优先,旧短连接 fallback)
>   - 新增 `aclose()` 关 pool + 关 PlaywrightSession
>   - `execute_tool_call` / `_find_servers_with_tool` / `get_all_tool_definitions` 三处统一通过新分派函数走 pool
> - `miroflow/agents/base.py`:
>   - `BaseAgent.aclose()` 级联到 `tool_manager.aclose()`
>   - `run_as_mcp_tool` 用 `try/finally` 关闭 sub-agent 自己的 pool
> - 接入点:
>   - `scripts/run_single_task.py` 在 finally 中 `asyncio.run(agent.aclose())`
>   - `miroflow/benchmark/task_runner.py::_task_worker` 在 finally 中 `loop.run_until_complete(agent.aclose())`
>   - `web_app/core/task_executor.py` 在 finally 中 `await agent.aclose()`
> - 单测:`tests/tool/test_session_pool.py`(8 个,含 spawn 唯一性、per-server lock、init/call timeout、idempotent close、closed-after-call 拒绝),全过
> - 既有 `tests/tool/test_parallel_tool_execution.py` 7 个无回归

### 设计

把 stdio per-call 短连接改成 **ToolManager 实例级长连接**。每个 server 在 ToolManager 生命周期内只 spawn 一次,所有工具调用共享同一会话。

### 新文件:`miroflow/tool/session_pool.py`

```python
# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Per-ToolManager pool of long-lived MCP client sessions."""

from __future__ import annotations

import asyncio
import os
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client

INIT_TIMEOUT_S = float(os.environ.get("MCP_INIT_TIMEOUT", "30"))
CALL_TIMEOUT_S = float(os.environ.get("MCP_CALL_TIMEOUT", "240"))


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
        self._closed = False

    async def __aenter__(self) -> "MCPSessionPool":
        await self._exit_stack.__aenter__()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    async def get_session(
        self, server_name: str, server_params: Any
    ) -> ClientSession:
        if self._closed:
            raise RuntimeError("MCPSessionPool is closed")
        if server_name in self._sessions:
            return self._sessions[server_name]
        async with self._spawn_lock:
            if server_name in self._sessions:
                return self._sessions[server_name]
            session = await self._open(server_params)
            self._sessions[server_name] = session
            self._server_locks[server_name] = asyncio.Lock()
            return session

    async def _open(self, params: Any) -> ClientSession:
        if isinstance(params, StdioServerParameters):
            r, w = await self._exit_stack.enter_async_context(stdio_client(params))
        elif isinstance(params, str) and params.startswith(("http://", "https://")):
            r, w = await self._exit_stack.enter_async_context(sse_client(params))
        else:
            raise TypeError(f"Unsupported server params: {type(params)}")
        session = await self._exit_stack.enter_async_context(
            ClientSession(r, w, sampling_callback=None)
        )
        await asyncio.wait_for(session.initialize(), timeout=INIT_TIMEOUT_S)
        return session

    async def call_tool(
        self,
        server_name: str,
        server_params: Any,
        tool_name: str,
        arguments: dict,
    ) -> Any:
        session = await self.get_session(server_name, server_params)
        async with self._server_locks[server_name]:
            return await asyncio.wait_for(
                session.call_tool(tool_name, arguments=arguments),
                timeout=CALL_TIMEOUT_S,
            )

    async def list_tools(self, server_name: str, server_params: Any) -> Any:
        session = await self.get_session(server_name, server_params)
        async with self._server_locks[server_name]:
            return await asyncio.wait_for(
                session.list_tools(), timeout=INIT_TIMEOUT_S
            )

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._exit_stack.aclose()
```

### 集成到 ToolManager — `miroflow/tool/manager.py`

**改动 1**:`__init__` 持有 pool

```python
def __init__(self, ...):
    ...
    self._session_pool = MCPSessionPool()
```

**改动 2**:`execute_tool_call` 的 stdio 分支(line ~387)和 sse 分支(line ~432)替换为:

```python
try:
    tool_result = await self._session_pool.call_tool(
        server_name, server_params, tool_name, arguments
    )
    # ... 现有的 content 提取 + blacklist 检查
except asyncio.TimeoutError:
    return {
        "server_name": server_name,
        "tool_name": tool_name,
        "error": (
            f"Tool execution timed out after {CALL_TIMEOUT_S:.0f}s. "
            "The MCP server may have stalled. You can retry, or "
            "break the work into smaller calls."
        ),
    }
except Exception as tool_error:
    # 跟现有路径一致
    return {...}
```

**改动 3**:`get_all_tool_definitions` 和 `_find_servers_with_tool` 里 4 处 `list_tools` 用法也改用 `self._session_pool.list_tools(...)`。

**改动 4**:加 `aclose` 方法:

```python
async def aclose(self) -> None:
    """Close all MCP sessions. Call once per ToolManager lifetime."""
    await self._session_pool.close()
```

### Agent 接入 — `miroflow/agents/iterative_agent_with_rollback.py`

在 Agent 类加:

```python
async def aclose(self) -> None:
    """Cascade close to tool manager."""
    if self.tool_manager is not None:
        await self.tool_manager.aclose()
```

需要查找 Agent 类的 tool_manager 属性名,可能叫别的。

### Task runner 接入 — `scripts/run_single_task.py` 或 `miroflow/benchmark/task_runner.py`

在 finally 块加(已有 try/finally 包了 P0 的 cleanup):

```python
finally:
    # ... 现有 sandbox cleanup ...
    try:
        asyncio.run(agent.aclose())  # 关 MCP sessions
    except Exception as exc:
        print(f"[Agent close] failed (non-fatal): {exc}")
```

**注意**:如果 `_run_single_task` 内部已经 await 完 agent 流程,这里需要单独跑一次 asyncio.run。或者把 close 调用挪到 `_run_single_task` 内的 finally(更优雅)。

### 灰度策略

加环境变量开关,**默认走旧路径**:

```python
# manager.py 顶部
USE_SESSION_POOL = os.environ.get("MCP_USE_SESSION_POOL", "0") == "1"

# execute_tool_call 里
if USE_SESSION_POOL:
    return await self._call_with_pool(...)
else:
    return await self._call_with_short_conn(...)  # 现有路径
```

灰度顺序:
1. 默认关:`MCP_USE_SESSION_POOL=0` → 行为不变,跑现有测试确认无回归
2. 题 A 开启:`$env:MCP_USE_SESSION_POOL = "1"` 跑题 A → 验证 stdio 长连接没破坏简单任务
3. 题 B 开启:重跑题 B 2-3 次 → 验证(a) 启动开销下降 (b) 不再卡死
4. 稳定一周后,删除短连接 fallback 路径

### 关键设计决策

| 决策 | 理由 |
|------|------|
| 每 server 一把 lock | MCP stdio 是 request/reply 单工流,**同 session 不能并发**,响应会交错读乱 |
| AsyncExitStack 管理 | stdio_client + ClientSession 的 `__aexit__` 顺序由 stack 保证 |
| 不做自动重连 | 首版让 LLM 看到 timeout 自然重试。dead-detect + 重连留 v2 |
| 不在 stdio_client 外包 wait_for | `__aexit__` 卡的话 wait_for 也救不了,得靠 init/call 各自的超时 |
| 双保险:长连接 + 超时 | 方案 A 的 wait_for 保留,长连接也可能 call_tool 卡(概率低) |

### 风险与回滚

**风险**:
- ToolManager.aclose 没被调 → MCP server 进程残留(用 atexit hook 兜底)
- 同 server 并发被串行化 → 现有 workload 几乎不触发(不同 turn 间天然串行)
- Session 中途崩 → 首版会让 LLM 看到 error,但 dict 里仍残留 dead session(下次访问会失败)。**这是 v2 必须修的**

**回滚**:`$env:MCP_USE_SESSION_POOL = "0"`(灰度策略保留旧路径)。

### 工作量

| 步骤 | 时间 |
|------|------|
| 写 `session_pool.py` + 单元测试 | 60min |
| 改 `manager.py`(env 开关 + 双路径) | 45min |
| 接入 agent / task_runner 的 aclose | 30min |
| 灰度回归(题 A → 题 B 各 2 次) | 45min |
| **总** | **~3 小时** |

---

## 四、回归验证命令

### 题 B(完整链路)

```powershell
# 跑前确认无孤儿
docker ps --filter label=miroflow.sandbox=1

# 开 debug(可选)
$env:SANDBOX_DEBUG_KERNEL = "1"
# 开方案 C(灰度做完后)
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
| 报告里 PNG 显示 | `report_*.md` 含 `![china_usa_co2_2000_2014.png](artifacts/task_0/china_usa_co2_2000_2014.png)` |
| plan.json 顶层 done | `cat plan.json` → 所有 status 都是 `done` |
| CAGR 公式渲染 | 报告里公式用 `$$...$$` 不是 `\[...\]` |
| 不再卡死 | 任务 3-5 分钟内完成,无 240s+ 静默期 |
| 启动开销下降 | task json 里相邻 `execute_tool_call` span 间隔从 ~500ms 降到 ~50ms |

### 看 stdio 死锁是否复现

```powershell
# 看主进程 + MCP server 子进程
powershell -NoProfile -Command "Get-Process python | Select-Object Id,StartTime,CPU,WS,Path | Format-Table"

# 跑中看 task json 最后事件
python -c "import json; d=json.load(open('logs/.../task_*.json', encoding='utf-8')); print(d['step_logs'][-5:])"
```

如果 `step_logs` 最后停在 `GPT5OpenAIClient.create_message` 的 `span_end`,且**之后无 `ToolManager.execute_tool_call` 的 `span_start`** 持续超过 240s,说明 stdio 还有问题。

---

## 五、文件清单(快速定位)

```
EulerFlow/
├── miroflow/
│   ├── tool/
│   │   ├── manager.py              # 方案 A 改了,方案 C 需要继续改
│   │   ├── session_pool.py         # 方案 C 新文件
│   │   └── mcp_servers/
│   │       └── code_sandbox_docker.py  # reaper 失活在这,方案 C 完成后 reaper 才能跑
│   ├── utils/
│   │   └── sandbox_cleanup.py      # P0 cleanup,已完成(用户后续手改优化)
│   └── agents/
│       └── iterative_agent_with_rollback.py  # 方案 C 需要加 aclose
├── config/prompts/
│   ├── prompt_compute_worker.yaml          # P2-1 改了
│   └── prompt_outer_deep_research_compute.yaml  # P2-2 改了
├── scripts/
│   └── run_single_task.py          # P0 加了 try/finally + cleanup
├── docs/
│   ├── deep_research_compute_sandbox_docker.md  # 产品/架构文档
│   └── HANDOFF_mcp_session_pool.md  # 本文件
└── logs/
    ├── sandboxes/registry.json     # docker reaper 的真相
    └── single_task_tests_docker/
        └── single_task_63524acc-...20260525_141215/  # 上次回归用例(P0 验证通过)
```

---

## 六、给新对话的开场白

新对话拿到这个文件后,建议先做:

1. `Read docs/HANDOFF_mcp_session_pool.md`(本文件)
2. `Read miroflow/tool/manager.py`(看方案 A 的现状)
3. `Read miroflow/utils/sandbox_cleanup.py`(看 P0 cleanup 的现状)
4. **不要重新做 P0 / P2 / 方案 A**,直接进入方案 C
5. 按 "三、未完成的方案 C" 一节执行:
   - 先写 `session_pool.py` + 单元测试
   - 改 `manager.py` 双路径 + env 开关
   - 接入 aclose 生命周期
   - 灰度回归

要点提示:
- 必须用 `AsyncExitStack` 管理 stdio_client(不能拆开手动 enter/exit,顺序会错)
- 每 server 一把 `asyncio.Lock`(MCP stdio 不可并发)
- 默认关闭长连接(`MCP_USE_SESSION_POOL=0`),保留 fallback
- 方案 A 的超时**不要删**,长连接路径里也要保留 `wait_for`

完成验收:题 B 连跑 5 次,0 次卡死,全部正常完成。
