# 参考：s12 Task Graph 持久化模式

> 来源：`D:\science\github\ref\learn-claude-code\agents\s12_task_system.py`
> 在 ResearchShrimp 中的应用：KSQ 图谱持久化

---

## 核心思想

任务状态存磁盘，不存对话历史。每个 task 是一个独立 JSON 文件，
agent 从磁盘读取任务图，而不是从 context 里回忆。

> "task state survives compression because it lives on disk, not only inside the conversation"

---

## 磁盘结构

```
.tasks/
  task_1.json   {"id":1, "subject":"...", "status":"completed", "blockedBy":[], "blocks":[2]}
  task_2.json   {"id":2, "subject":"...", "status":"pending",   "blockedBy":[1], "blocks":[3]}
  task_3.json   {"id":3, "subject":"...", "status":"pending",   "blockedBy":[2], "blocks":[]}
```

## 任务记录字段

```python
{
    "id": int,
    "subject": str,
    "description": str,
    "status": "pending" | "in_progress" | "completed" | "deleted",
    "blockedBy": List[int],   # 必须先完成的 task id
    "blocks": List[int],      # 完成后解锁的 task id
    "owner": str,             # 认领该任务的 agent（可选）
}
```

## 依赖自动解锁（_clear_dependency）

task 完成时，从所有其他 task 的 `blockedBy` 列表中移除自身：

```python
def _clear_dependency(self, completed_id: int):
    for f in self.dir.glob("task_*.json"):
        task = json.loads(f.read_text())
        if completed_id in task.get("blockedBy", []):
            task["blockedBy"].remove(completed_id)
            self._save(task)
```

## 工具集

```python
task_create(subject, description)
task_update(task_id, status, owner, addBlockedBy, addBlocks)
task_list()   # 紧凑概览，用于注入 agent context
task_get(task_id)
```

`task_list` 输出示例（注入 Planning Agent context 时使用）：
```
[x] #1: Understand mechanism of X
[>] #2: Find evidence for Y  (blocked by: [])
[ ] #3: Synthesize conclusion  (blocked by: [2])
```

## 双向依赖维护

`add_blocks` 时同步更新被阻塞方的 `blockedBy`：

```python
if add_blocks:
    task["blocks"] = list(set(task["blocks"] + add_blocks))
    for blocked_id in add_blocks:
        blocked = self._load(blocked_id)
        if task_id not in blocked["blockedBy"]:
            blocked["blockedBy"].append(task_id)
            self._save(blocked)
```

---

## 在 ResearchShrimp 中的映射

| s12 概念 | ResearchShrimp 映射 |
|---|---|
| `.tasks/` 目录 | `.research/ksqs/{query_id}/` |
| `task_{id}.json` | `ksq_{id}.json` |
| `blockedBy` / `blocks` | KSQ 依赖关系 |
| `task_list()` | Planning Agent 每次调用时读取的图谱概览 |
| `_clear_dependency` | KSQ approved → 解锁下游 KSQ |
| `owner` | 当前执行该 KSQ 的 Search/Read Agent |

额外字段（ResearchShrimp 新增）：
```python
"spawned_by": str | None,   # 动态新增时填父 KSQ id
"attempts": int,             # Harness 注入次数
"harness_level": str | None, # L0 | L1 | L2 | null
"summary": dict | None,      # KSQSummary，completed 后写入
```
