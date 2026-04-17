# 参考：s09 Memory System 持久化模式

> 来源：`D:\science\github\ref\learn-claude-code\agents\s09_memory_system.py`
> 在 ResearchShrimp 中的应用：跨 Query 知识积累

---

## 核心思想

Memory 只存跨 session 有价值、且无法从代码/数据中重新推导的信息。

> "Memory only stores cross-session information that is still worth recalling later
>  and is not easy to re-derive from the current repo."

**存什么：**
- 用户偏好 / 反复出现的反馈
- 项目中非显而易见的约定或决策原因
- 外部资源的指针

**不存什么：**
- 可从代码结构重新读取的内容
- 临时任务状态
- 密钥或凭证

---

## 磁盘结构

```
.memory/
  MEMORY.md          # 索引文件，200 行上限，每条一行
  prefer_tabs.md     # 单条 memory 文件
  review_style.md
  incident_board.md
```

## 单条 Memory 文件格式（frontmatter）

```markdown
---
name: short_identifier
description: one-line summary（用于决定是否相关，要具体）
type: user | feedback | project | reference
---

memory 正文内容（多行 OK）
```

## 四种类型

| 类型 | 适用内容 |
|---|---|
| `user` | 用户偏好、角色、工作习惯 |
| `feedback` | 纠正过的行为、已验证的做法（记录 why） |
| `project` | 非显而易见的项目约定、决策背景 |
| `reference` | 外部资源位置（ticket board、dashboard URL） |

## MEMORY.md 索引格式

```markdown
# Memory Index

- short_identifier: one-line description [type]
- another_memory: another description [type]
...（上限 200 行）
```

## MemoryManager 关键接口

```python
memory_mgr.load_all()              # 扫描 .memory/ 目录，加载所有文件
memory_mgr.load_memory_prompt()    # 构建注入 system prompt 的 memory 段落
memory_mgr.save_memory(name, description, type, content)  # 写文件 + 重建索引
```

`load_memory_prompt` 按 type 分组输出，注入 system prompt 时使用。

## DreamConsolidator（整合器）

7 门控检查后触发，防止 memory 变成噪音堆：

```python
PHASES = [
    "Orient: scan MEMORY.md index",
    "Gather: read individual memory files",
    "Consolidate: merge related, remove stale",
    "Prune: enforce 200-line limit",
]
```

触发条件（7 门控）：
1. enabled 标志为 True
2. memory 目录存在且有文件
3. 非 plan mode
4. 距上次整合 > 24 小时
5. 距上次扫描 > 10 分钟
6. session 数量 ≥ 5
7. 无其他进程持有 PID 锁

---

## 在 ResearchShrimp 中的映射

| s09 概念 | ResearchShrimp 映射 |
|---|---|
| `.memory/` 目录 | `.research/memory/` |
| `MEMORY.md` 索引 | 同，200 行上限 |
| `type: reference` | paper cache（L0 摘要 + 元数据） |
| `type: project` | ksq_answers（可复用 KSQ 摘要） |
| `type: feedback` | search_patterns（有效/无效搜索策略） |
| `type: project` | query_state（当前 query 元数据） |
| DreamConsolidator | Digest（合并 ksq_answers，清理 patterns，LRU 淘汰 paper cache） |

ksq_answers 额外 frontmatter 字段：
```markdown
---
name: ksq_answer_a1b2c3
description: KSQ about mechanism of X in Y context
type: project
question_hash: a1b2c3d4e5f6   # 用于语义相似查找
---
```
