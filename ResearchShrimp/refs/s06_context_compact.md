# 参考：s06 Context Compact 四杠压缩模式

> 来源：`D:\science\github\ref\learn-claude-code\agents\s06_context_compact.py`
> 在 ResearchShrimp 中的应用：Explorer context 的 token 效率控制

---

## 核心思想

压缩不是删除历史，而是把细节**重新定位到磁盘**，让 agent 可以无限工作
而不撞上 context 上限。

> "Compaction is not deleting history — it's relocating detail so the agent
>  keeps working indefinitely without running out of context."

---

## 四杠策略

### Lever 0：大输出落盘（Persisted Output）

触发阈值：单次工具输出 > `PERSIST_THRESHOLD`（默认 30,000 字符）

做法：
- 原始内容写入 `.task_outputs/tool-results/{tool_use_id}.txt`
- context 中替换为预览标记：`[output stored at path/to/file, preview: ...]`

```python
PERSIST_THRESHOLD = 30000
PREVIEW_CHARS = 2000

def persist_large_output(tool_use_id, output):
    if len(output) <= PERSIST_THRESHOLD:
        return output
    stored_path = TOOL_RESULTS_DIR / f"{tool_use_id}.txt"
    stored_path.write_text(output)
    preview = output[:PREVIEW_CHARS]
    return f"[Large output stored at {stored_path}\nPreview:\n{preview}\n...]"
```

### Lever 1：旧工具结果微压缩（Micro-Compact）

触发条件：保留最近 N 条工具结果，更老的替换为占位符

```python
KEEP_RECENT_TOOL_RESULTS = 3

# 旧的 tool_result 内容被替换为：
"[Previous tool_result: {tool_name} output stored/summarized]"
```

### Lever 2：全局自动压缩（Auto-Compact）

触发条件：整个 context 估算大小 > `CONTEXT_LIMIT`

做法：
- 调用 LLM 对当前对话生成摘要
- 用摘要替换全部消息历史，继续工作

```python
CONTEXT_LIMIT = 50000

def compress_conversation(messages):
    # 调用 LLM 生成摘要
    summary = call_llm_for_summary(messages)
    # 返回仅包含摘要的压缩后消息列表
    return [{"role": "user", "content": f"[Conversation summary]\n{summary}"}]
```

### Lever 3：手动压缩（Manual Compact）

模型自行判断时机，主动调用 `compact` 工具触发压缩。
适用于模型意识到上下文即将超限但尚未触发自动压缩阈值时。

---

## CompactState 状态追踪

```python
@dataclass
class CompactState:
    has_compacted: bool = False
    last_summary: str = ""
    recent_files: list[str] = field(default_factory=list)
```

`recent_files` 追踪最近访问的 5 个文件路径，压缩后可快速恢复上下文。

---

## 关键常量（可按项目调整）

```python
CONTEXT_LIMIT = 50000           # 触发 Auto-Compact 的 context 大小上限
KEEP_RECENT_TOOL_RESULTS = 3    # Micro-Compact 保留的最近工具结果数
PERSIST_THRESHOLD = 30000       # 触发 Lever 0 落盘的单次输出大小
PREVIEW_CHARS = 2000            # 落盘后在 context 中保留的预览字符数
```

---

## 在 ResearchShrimp 中的映射

| s06 杠 | ResearchShrimp 触发点 | context 中留下的内容 |
|---|---|---|
| Lever 0（大输出落盘） | search/read 原始结果 → paper cache | `[Read: {title}, stored at memory/papers/{id}]` |
| Lever 1（micro-compact） | KSQ 完成后的原始步骤 | `[KSQ_001 completed: {summary_ref}]` |
| Lever 2（auto-compact） | Explorer context > 阈值 | 强制触发 KSQ 边界压缩 |
| Lever 3（Planning Agent） | Planning Agent 天然无状态 | 每次调用本身就是完全 compact |

### ResearchShrimp 的压缩阈值

```python
TOKEN_BUDGET = {
    "explorer_context_compact_threshold": 12000,  # Lever 2 触发点
    "keep_recent_ksq_steps": 1,                   # Lever 1：只保留当前 KSQ 的步骤
}
```

### KSQ 边界压缩流程

```
KSQ_i 被 Supervisor 验收通过
  ↓
将 KSQ_i 的所有原始步骤压缩为 KSQSummary（≤300 tokens）
  ↓
KSQSummary 写入 .research/memory/ksq_answers/{hash}.md
  ↓
Explorer context 中 KSQ_i 的位置替换为 [KSQ_i: {summary_ref}]
  ↓
进入 KSQ_{i+1}，context 干净
```
