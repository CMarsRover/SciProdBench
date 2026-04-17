# RetryContext — 跨 attempt 搜索记忆机制

> 实现日期：2026-04-14  
> 涉及文件：`core/types.py` · `core/ksq.py` · `agents/supervisor.py` · `agents/search.py` · `loop/main_loop.py`

---

## 1. 问题背景

KSQ 在 Supervisor 拒绝后会被 rollback 至 `pending` 状态，并在下次循环中重新调度。
Rollback 前，当次 attempt 积累的所有信息（搜索词、浏览 URL、被拒原因）被完全丢弃，
导致 Search Agent 在每次 retry 中重复同一组语义高度相似的搜索查询，
既浪费 SerpApi 配额，又无法突破 Supervisor 的质量门槛。

**核心症状**（来自实际日志）：

```
iteration 1 — ksq_005: "Viral Accommodation" model Flegel RNAi ...
iteration 2 — ksq_005: "Viral Accommodation" model Flegel RNAi ...   ← 重复
iteration 3 — ksq_005: "Viral Accommodation" model Flegel RNAi ...   ← 重复
```

---

## 2. 解决方案概述

在 KSQ 对象上增加 `retry_context: RetryContext` 字段，作为**跨 attempt 的持久化记忆通道**：

- 每次 rollback 时，将本次 attempt 的搜索足迹（queries + URLs）和 Supervisor 的拒绝原因
  及下次搜索建议追加写入 `retry_context`。
- 下次 attempt 开始时，Search Agent 的 prompt 中注入 `RETRY CONTEXT` 段落，
  明确禁止重复已搜词并提供新方向。

---

## 3. 数据结构（`core/types.py`）

### `AttemptRecord`

记录单次 attempt 的搜索足迹：

```python
@dataclass
class AttemptRecord:
    attempt_n: int                  # 第几次 attempt（1-indexed）
    searched_queries: List[str]     # 本次调用 search() 的所有 query 字符串
    browsed_urls: List[str]         # 本次调用 browse()/fetch_l1() 的所有 URL
    rejection_reason: str           # Supervisor 的拒绝原因
    search_advice: str              # Supervisor 给出的下次搜索方向建议
```

### `RetryContext`

聚合多次 attempt 的记录，提供只读便捷属性：

```python
@dataclass
class RetryContext:
    records: List[AttemptRecord]

    exhausted_queries  # 所有历史 queries（去重，保序）
    exhausted_urls     # 所有历史 URLs（去重，保序）
    latest_advice      # 最近一次 Supervisor 的搜索建议
    latest_rejection   # 最近一次拒绝原因
```

`RetryContext` 随 KSQ 一起序列化到磁盘（`retry_context` 字段），格式兼容现有 `to_dict()` / `from_dict()` 体系。

---

## 4. 数据流

```
Search Agent 执行
  ↓ 每次 search(query) → 记录到 this_attempt_queries
  ↓ 每次 browse(url) / fetch_l1(url) → 记录到 this_attempt_urls
  ↓ signal_done 时：将两个列表写入 signal_done_payload

Supervisor evaluate_ksq
  ↓ 返回 eval_result，新增 search_advice 字段

main_loop rollback 路径
  ↓ 从 signal_done_payload 或 search_result 取出 queries/urls
  ↓ 构建 AttemptRecord
  ↓ 追加到 current_ksq.retry_context.records
  ↓ ksq_update(..., retry_context=updated_rc)
  ↓ _rollback_ksq() → status = pending

下次 attempt
  ↓ Search Agent 读取 ksq.retry_context
  ↓ 如果 records 非空，在 user_message 注入 RETRY CONTEXT 段落
  ↓ Agent 被明确指示：不重复 exhausted_queries，不访问 exhausted_urls，遵循 latest_advice
```

---

## 5. 各文件改动

### `core/types.py`

- 新增 `AttemptRecord` dataclass（序列化 / 反序列化）
- 新增 `RetryContext` dataclass（序列化 / 反序列化 + 只读属性）
- `KSQ` 新增字段：`retry_context: RetryContext = field(default_factory=RetryContext)`
- `KSQ.to_dict()` 增加 `"retry_context"` 键
- `KSQ.from_dict()` 增加 `retry_context=RetryContext.from_dict(...)` 反序列化（向后兼容：缺省时返回空 `RetryContext()`）

### `core/ksq.py`

- `ksq_update()` 的 `allowed` 集合增加 `"retry_context"`

### `agents/supervisor.py`

- `_KSQ_EVAL_SYSTEM` prompt JSON schema 增加 `"search_advice"` 字段，要求 LLM 在拒绝时给出具体、可操作的下次搜索方向（≤60 词，approved 时为 null）
- `evaluate_ksq()` 所有返回路径增加 `"search_advice"` 键（从 parsed JSON 中提取）

### `agents/search.py`

- `_SYSTEM_PROMPT` 增加关于 RETRY CONTEXT 的说明段落
- `run()` 新增局部变量 `this_attempt_queries: List[str]` 和 `this_attempt_urls: List[str]`
- 工具调用循环：`search()` 调用时记录 query；`browse()` / `fetch_l1()` 调用时记录 URL
- `run()` 构建 `user_message` 时：当 `ksq.retry_context.records` 非空，在 KSQ 描述之后注入 `## RETRY CONTEXT` 段落
- `signal_done` 分支：在 `signal_done_payload` 中写入 `searched_queries` 和 `browsed_urls`
- `run()` 返回值增加顶层 `"searched_queries"` 和 `"browsed_urls"`（供 signal_done 未触发时回传）

### `loop/main_loop.py`

- 导入 `AttemptRecord`
- rollback 路径（`else` 分支）：
  1. 优先从 `signal_done_raw` 取 queries/urls，回退到 `search_result` 顶层字段
  2. 构建 `AttemptRecord`，追加到 `current_ksq.retry_context`
  3. `ksq_update(..., retry_context=updated_rc)` 持久化
  4. `KSQ_ROLLED_BACK` 事件 payload 增加 `search_advice`
  5. 日志行增加 `queries_logged` / `urls_logged` 计数

---

## 6. RETRY CONTEXT prompt 示例

当 ksq_005 进入第 3 次 attempt 时，user_message 中会出现：

```
## RETRY CONTEXT — Attempt 3
This KSQ has been attempted 2 time(s) without approval.

**Exhausted queries (DO NOT repeat these):**
  - "Viral Accommodation" model Flegel RNAi reverse transcriptase vDNA immune memory
  - "viral accommodation" "innate immune memory" RNAi vcDNA RT-mediated mechanism relationship
  - "Viral Accommodation" model vs "Innate Immune Memory" invertebrates RNAi RT-mediated mechanisms
  (... 更多)

**Exhausted URLs (DO NOT browse these again):**
  - https://www.researchgate.net/publication/342938139_...
  - https://www.frontiersin.org/journals/immunology/articles/...

**Last rejection reason:** Answer lacks mechanistic comparison between the two models; only describes them separately without addressing how RT-mediated vcDNA synthesis relates to innate immune memory.

**Suggested direction for this attempt:** Search directly for Flegel 2020 review comparing viral accommodation and innate immune memory, or look for papers citing both concepts in the same abstract using PubMed MeSH terms.
```

---

## 7. 向后兼容

- 现有磁盘上的 KSQ JSON 文件没有 `retry_context` 键 → `from_dict()` 默认返回空 `RetryContext()`，首次 attempt 不注入任何 RETRY CONTEXT 段落，行为与改动前完全一致。
- `signal_done_payload` 增加的 `searched_queries` / `browsed_urls` 字段不影响 `_build_ksqdone_payload()`，该函数只读取已有键。

---

## 8. 预期效果

| 指标 | 改动前 | 改动后（预期） |
|------|--------|---------------|
| 同一 KSQ 不同 attempt 的查询重叠率 | ~90% | <20% |
| SerpApi 重复调用次数 | 高 | 显著降低 |
| retry 成功率 | 低（同样策略） | 提升（不同方向） |
| KSQ JSON 文件大小 | 基线 | +约 200-500 bytes / attempt（可忽略） |
