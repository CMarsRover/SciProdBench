# Trajectory A/B 分析流程

> 用途：在 harness/prompt 改动前后，从单任务的 `single_task_*` 日志中量化 agent 行为变化（成本、turn 数、并行度、工具组合），并判断改动是真效益还是回归。
>
> 适用前提：`logs/single_task_tests/` 下产出的标准目录结构（含 `task_*.json`、`billing_*.txt`、`plan.json`、`report_*.md`）。

---

## 一、设计哲学

行为变化必须可证伪。**不读完整 trajectory，只看分布**。原始 `task_*.json` 通常 1-3 MB，一旦 Read 进上下文就吃光预算且没有比较视角；本流程通过 4 段独立 Python 脚本提取 4 层指标，每层都能单独证实或证伪一个假设。

### 三层指标体系

| 层 | 指标 | 来源 | 回答的问题 |
|---|---|---|---|
| L1 全局 | cost / tokens / 工具次数 | `billing_*.txt` | 总账有没有变 |
| L2 结构 | turn 数 / 子任务数 / 计划编辑次数 | `plan.json` + span 计数 | 工作流形态是否改变 |
| L3 行为 | 每 turn 工具数分布、宽度分布 | `step_logs[*].path` | 模型在每一步的决策风格 |
| L4 语义 | 多工具 turn 的工具名组合 | `log_info` 抓取 | "并行"是真 fan-out 还是 plan+search 同 turn |

L1 是必要条件（成本必须下降），L2/L3 决定原因，L4 决定结论方向（"宽度=2" 是真节省还是浪费完全靠这一层定性）。

---

## 二、输入：日志目录结构

```
logs/single_task_tests/single_task_<uuid>_<YYYYMMDD_HHMMSS>/
├── billing_<uuid>.txt                  # L1 来源：cost / token / 工具次数摘要
├── plan.json                           # L2 来源：最终 plan 树（subtask 数、状态、notes）
├── plan.json.lock                      # 忽略
├── report_<uuid>.md                    # 质量来源：最终报告，对比章节结构和引用密度
└── task_<uuid>_attempt_*_retry_*.json  # L2/L3/L4 来源：完整 trajectory（巨大，禁止直接 Read）
```

`task_*.json` 顶层 schema：
```
{
  "task_meta":    {start_time, end_time, status, ...},
  "current_span": null,
  "agent_states": {"main_agent": ..., "agent-worker": ...},
  "worker_runs":  {...},
  "step_logs":    [ ... 数百到数千条 ... ]
}
```

`step_logs` 每条事件 schema：
```python
{
  "type": "span_start" | "span_end" | "log_info" | "log_debug" | "log_error",
  "span_id": "sp_xxx",
  "parent_span_id": "sp_yyy" | null,
  "path": "IterativeAgentWithToolAndRollback(main_agent).run->...",  # 仅 span_*
  "msg": "...",                                                       # 仅 log_*
  "ts": "ISO8601",
  "seq": 整数，全局递增
}
```

关键路径片段：
- `main_agent).run->GPT5OpenAIClient().create_message` — main agent 的 LLM turn
- `main_agent).run->ToolManager().execute_tool_call` — main agent 的单次工具执行
- `agent-worker).run->GPT5OpenAIClient().create_message` — worker 的 LLM turn
- `agent-worker).run->ToolManager().execute_tool_call` — worker 的单次工具执行（每个工具一个 span，并行执行时多 span 同时活跃）

工具名从 `log_info` 抓：
```
"Connecting to server '<server>' to call tool '<tool>'..."
```

---

## 三、四段分析脚本

> 全部脚本只读 `task_*.json`，不修改任何文件，可重复执行。
> 使用方式：替换 `LOG_DIR_*` 为你要对照的两个目录的相对路径。

### 脚本 1：L1 全局账本对照

直接 cat `billing_*.txt` 即可，无需 Python。建议同时摘 `plan.json` 看子任务终态：

```bash
# 双向对照
diff -y \
  <(cat logs/single_task_tests/<RUN_BEFORE>/billing_*.txt) \
  <(cat logs/single_task_tests/<RUN_AFTER>/billing_*.txt)
```

输出关注：
- `输入 tokens` —— turn 数 × 平均 prefix 长度的代理量
- `输出 tokens` —— synthesis 长度的代理量（与 turn 数解耦）
- `edit_plan` 次数 —— 计划稳定性指标，频繁编辑 = plan 不稳定
- `serper-search::google_search` / `jina-scrape::scrape_and_extract_info` 次数 —— 实际外部检索量（billing 日志格式为 `server::tool`）

### 脚本 2：L2 结构 + L3 宽度分布
> **注**：以下脚本（2/3/4）以内联形式定义在本文档中，未作为独立文件落地到 `scripts/` 目录。使用前需手动将代码保存为对应文件。路径匹配模式中的 `GPT5OpenAIClient` 为实验期间使用的客户端类名，换用其他 LLM client 时需相应修改。

按 span path 分类 LLM turn 与 tool exec，按 seq 顺序穿成时间轴，归约出 "每个 LLM turn 后跟了几个工具调用"。

```python
# scripts/analyze_turns.py
import json, sys
from collections import Counter

def analyze(path, label):
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    steps = data['step_logs']
    spans = [s for s in steps if s.get('type') == 'span_start']

    worker_events, main_events = [], []
    for s in spans:
        p = s.get('path', '')
        if 'agent-worker' in p:
            if p.endswith('GPT5OpenAIClient().create_message'):
                worker_events.append(('LLM', s['seq']))
            elif p.endswith('ToolManager().execute_tool_call'):
                worker_events.append(('TOOL', s['seq']))
        else:
            if p == 'IterativeAgentWithToolAndRollback(main_agent).run->GPT5OpenAIClient().create_message':
                main_events.append(('LLM', s['seq']))
            elif p == 'IterativeAgentWithToolAndRollback(main_agent).run->ToolManager().execute_tool_call':
                main_events.append(('TOOL', s['seq']))
    worker_events.sort(key=lambda x: x[1])
    main_events.sort(key=lambda x: x[1])

    def per_turn(events):
        """A turn = one LLM call + N tool calls before next LLM call."""
        turns, cur = [], None
        for kind, _ in events:
            if kind == 'LLM':
                if cur is not None: turns.append(cur)
                cur = 0
            else:
                if cur is not None: cur += 1
        if cur is not None: turns.append(cur)
        return turns

    wt = per_turn(worker_events)
    mt = per_turn(main_events)

    print(f'=== {label} ===')
    print(f'  total steps: {len(steps)}, total spans: {len(spans)}')
    print(f'  Worker turns ({len(wt)}): {wt}')
    print(f'  Worker dist:   {dict(Counter(wt))}')
    if wt:
        print(f'  Worker mean={sum(wt)/len(wt):.2f}  max={max(wt)}  '
              f'total_tools={sum(wt)}  multi-tool turns={sum(1 for x in wt if x>1)}/{len(wt)}')
    print(f'  Main turns   ({len(mt)}): {mt}')

    # Wall clock
    starts = [x.get('start_ts') for x in steps if x.get('type') == 'span_start' and x.get('start_ts')]
    ends   = [x.get('end_ts') or x.get('start_ts') for x in steps if x.get('type') == 'span_end']
    if starts and ends:
        dur = max(ends) - min(starts)
        print(f'  Wall = {dur:.1f}s = {dur/60:.2f}min')

if __name__ == '__main__':
    for path in sys.argv[1:]:
        analyze(path, path.split('/')[-2])
        print()
```

调用：
```bash
python scripts/analyze_turns.py \
  logs/single_task_tests/<RUN_BEFORE>/task_*.json \
  logs/single_task_tests/<RUN_AFTER>/task_*.json
```

输出范例（来自 fan-out 4-commit 验证）：
```
=== RUN_BEFORE ===
  Worker turns (30): [2, 1, 1, 1, ..., 1, 0]
  Worker dist: {2: 1, 1: 28, 0: 1}
  Worker mean=1.00  max=2  total_tools=30  multi-tool turns=1/30
=== RUN_AFTER ===
  Worker turns (10): [2, 2, 4, 2, 2, 4, 4, 2, 1, 0]
  Worker dist: {2: 5, 4: 3, 1: 1, 0: 1}
  Worker mean=2.30  max=4  total_tools=23  multi-tool turns=8/10
```

### 脚本 3：L4 工具组合解码

宽度 ≥ 2 的 turn 必须看清"哪两个工具一起发"，否则无法区分：
- 真 fan-out（如 `search + search` 多源并行）
- Commit 4 同 turn（如 `edit_plan + search`，纯节省）
- 验证型并行（如 `search + scrape` 异构验证）

```python
# scripts/decode_turn_composition.py
import json, re, sys
from collections import Counter

def decode(path):
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    steps = sorted(data['step_logs'], key=lambda x: x.get('seq', 0))

    path_by_span = {}
    worker_turns, cur_turn = [], None
    in_worker = False

    for s in steps:
        t = s.get('type')
        if t == 'span_start':
            sp = s.get('path', '')
            path_by_span[s.get('span_id')] = sp
            if 'agent-worker' in sp and sp.endswith('create_message'):
                if cur_turn is not None:
                    worker_turns.append(cur_turn)
                cur_turn = []
            if 'agent-worker' in sp:
                in_worker = True
        elif t == 'span_end':
            sp = path_by_span.get(s.get('span_id'), '')
            if sp.endswith('agent-worker).run'):
                in_worker = False
        elif t == 'log_info':
            m = re.match(r"Connecting to server '([^']+)' to call tool '([^']+)'", s.get('msg', ''))
            if m and in_worker and cur_turn is not None:
                cur_turn.append(f'{m.group(1)}::{m.group(2)}')

    if cur_turn is not None:
        worker_turns.append(cur_turn)

    print(f'=== {path} ===')
    for i, turn in enumerate(worker_turns, 1):
        sig = ' + '.join(t.split('::')[1] for t in turn) if turn else '(no tools)'
        print(f'  Turn {i:2d} (n={len(turn)}): {sig}')

    print(f'\n  Total worker tool calls: {sum(len(t) for t in worker_turns)}')
    print(f'  Tool freq: {dict(Counter(t for turn in worker_turns for t in turn))}')
    print(f'\n  Multi-tool compositions:')
    for turn in worker_turns:
        if len(turn) >= 2:
            print(f'    {" + ".join(t.split("::")[1] for t in turn)}')

if __name__ == '__main__':
    for path in sys.argv[1:]:
        decode(path)
        print()
```

输出范例（反例验证：单事实查找）：
```
Turn 1 (n=1): edit_plan
Turn 2 (n=1): google_search
Turn 3 (n=2): scrape_and_extract_info + scrape_and_extract_info   # 真 fan-out
Turn 4 (n=2): edit_plan + google_search                            # Commit 4 同 turn
Turn 5 (n=2): scrape_and_extract_info + google_search              # 异构验证
Turn 6 (n=2): google_search + edit_plan                            # Commit 4 同 turn
Turn 7 (n=1): edit_plan
Turn 8 (n=0): (no tools)
```

### 脚本 4：报告质量比较

```python
# scripts/compare_reports.py
import re, sys

def summary(path):
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    headings = re.findall(r'^(#{1,4})\s+(.+)$', text, flags=re.M)
    h1 = [h[1] for h in headings if h[0] == '#']
    h2 = [h[1] for h in headings if h[0] == '##']
    h3 = [h[1] for h in headings if h[0] == '###']
    cites = re.findall(r'\[\d+\]', text)
    urls  = re.findall(r'https?://\S+', text)
    print(f'=== {path} ({len(text)} chars) ===')
    print(f'  H1: {h1}')
    print(f'  H2 ({len(h2)}): {h2}')
    print(f'  H3 ({len(h3)}): first 8 = {h3[:8]}')
    print(f'  citations: {len(cites)}  urls: {len(urls)}  unique-urls: {len(set(urls))}')

if __name__ == '__main__':
    for p in sys.argv[1:]:
        summary(p)
        print()
```

只看结构与引用密度，禁止把全文塞进上下文。

---

## 四、解读决策树

### Step 1：L1 是否净改善
- **成本下降 + 输入 tokens 同幅下降** → 可能是 turn 数减少（继续 L2）
- **成本上升 / 持平** → 改动可能无效或负面，按 L2 验证
- **输入大降但输出大增** → synthesis 变长，可能质量提升或冗余，看 L4 报告比较

### Step 2：L2 turn 形态是否改变
| Worker turns 变化 | 可能解读 |
|---|---|
| 大幅下降（>30%）| 同 turn 打包生效（Commit 4 类）或 plan 更稳定 |
| 持平、宽度上升 | 真 fan-out 启用（Commit 1+3 类）|
| 上升 | 改动引入回归，立刻 revert 候选 |

| edit_plan 次数变化 | 可能解读 |
|---|---|
| 大幅下降 | plan 更稳定 / 同 turn 合并入 search |
| 上升 | plan 抖动加剧，prompt 引导有问题 |

### Step 3：L3 宽度分布告诉你模型决策风格
- 分布 `{1: N, 0: 1}`（一字型）→ 严格串行，模型未利用并行
- 分布 `{1: a, 2: b, ...}`（多模态）→ 模型按任务自适应
- 分布 `{4+: ...}` 占比高 → 重度 fan-out，简单任务慎用

**警戒值**：mean_width > 3 或单任务 width=4+ 比例 > 30% 时，需要靠 L4 确认是否在浪费。

### Step 4：L4 决定"宽度增加"的方向

宽度 = 2 的 turn 工具组合分类：
| 组合 | 含义 | 价值 |
|---|---|---|
| `search + search` | 多源 fan-out | 任务多维独立时正面，单事实时负面 |
| `scrape + scrape` | 多源验证 | 学术/事实任务通常正面 |
| `edit_plan + search/scrape` | Commit 4 同 turn | **永远是节省** |
| `search + scrape` | 链式工具一次发出 | 通常正面（节省一次决策开销）|

**关键判读规则**：如果多工具 turn 主要是 `edit_plan + X`，那 mean_width 上升不构成"模型变贪心"，而是机制性节省，简单任务也安全。

### Step 5：质量门控
报告 H2/H3 数量、引用数、unique URL 数三项中两项不退步 → 质量持平。否则需要回看具体节标题对照。

---

## 五、反例验证模板

每次正向验证后必须配一道**反例题**，确认改动没有把简单任务也推向 fan-out 浪费。

模板：
1. 选一道**确定性单事实题**（"X 论文的 DOI / 通信作者 / 发表年份"）
2. 期望基线：worker turns ≤ 3，mean_width ≈ 1.0，main agent 调用 1 个 worker
3. 跑现状版本
4. 用脚本 2+3 检查实际分布
5. 三层判读：
   - main fan-out 出现 → **决策表行 1 失效，必须改 prompt**
   - worker mean_width > 1.5 但全是 `edit_plan + X` → **机制性节省，不是问题**
   - worker mean_width > 1.5 且有 `search + search` → **决策表过度激励，需加反例**
   - worker turns 远超预期但 fan-out 节制 → **plan 分解层问题，与决策表无关**

---

## 六、已完成的验证归档

| 实验 | 任务 | N | 日志目录后缀 / 详细文档 | 关键产出 |
|---|---|---|---|---|
| Baseline (commit `fc2a126`) | CLSI/MDR 折点误差累积 | 1 | `single_task_3f4d99e6...135049` | 30 worker turns / mean=1.00 / `{1:28}` 一字型 |
| 4-commit After (`4a7e568`) | 同上 | 1 | `clsi_comit1-4 ... 3b6d3aa4...140238` | 10 worker turns / mean=2.30 / `{4:3, 2:5}` 多模态，**-50% cost / -67% turns** |
| 反例验证 (`4a7e568`) | Magiorakos 2012 论文通信作者 + DOI | 1 | `doiSearch_comit1-4 ... af9fa84d...145104` | 8 worker turns / mean=1.38；多工具 turn 4 个中 3 个是 `edit_plan + X`，**fan-out 未被滥用，决策表行 1 大体生效** |
| Edit 1-4 反例题复测 | 同上 DOI 题 | 1 | `doi_new ... ff403e51...152559` | plan 树塌成 1 项 / edit_plan 6→2；6 次 scrape 主要是 Wiley 403 失败重试，与 prompt 无关 |
| **Edit 1-4 CLSI N=5 复测** | CLSI/MDR 折点误差累积 | **5** | [n5_clsi_edit1to4.md](n5_clsi_edit1to4.md) | **墙钟 -67% (5/5)** 是唯一通过 robust 验证的效益；其余指标中位数 ±11% 内持平；Prior_#2 单 run "回归"判断被推翻 |

详细分析与结论见 memory：
- `project_fanout_validation.md` —— 4-commit 主验证
- 反例验证：决策表通过，但暴露 plan 过度分解的潜在问题（不属本批改动责任）
- Edit 1-4 N=5：详见上表所链文档

---

## 七、流程局限

1. **N=1 不可下方向性结论**（**经 N=5 复测验证的硬规则**）：在 Edit 1-4 CLSI 实验中，单 run 给出 "cost +55% / output +73% / Plan 失控"，N=5 复测后中位数变为 "-5% / -3% / 4-of-5 干净"。**任何 prompt/harness 改动的方向性效应判定必须 N≥3**；N=1 只能用来发现"出现了什么新现象"，不能下"是否变好"结论。详见 [n5_clsi_edit1to4.md](n5_clsi_edit1to4.md) §6.1。
2. **中位数 + 极差 > 均值 + 标准差**：小样本且有 outlier 时，均值会被 outlier 拉偏。报告时用 `min / median / max` 比 `mean ± stdev` 更稳健。
3. **Baseline 也需 N≥3**：所有"X% 改善"结论的分母都是 baseline 的真实分布，不是 baseline 的一个点。否则改善幅度可能是 baseline 那次偏 +1σ 高造成的假象。
4. **质量评估弱**：报告比较只看结构与引用数，不评估正确性。字数 +18%、引用 +14%、URL +43% 不等于真质量提升。重大改动前需建 5-10 项 rubric 盲评。
5. **跨任务普适性未证**：单任务的 N=5 也只能下"该任务上的效应"结论。Edit 1-4 在 CLSI 上的"墙钟 -67%"不能直接外推到其他任务形态。要做跨任务结论需 task fixture × N≥3 矩阵。
6. **不区分模型噪声**：同一改动跑两次也会有差异。**差异 ≤ 20% 不应下"改动有效"结论**；差异在 N=5 中位数 ±10% 内应判为"持平"。
7. **wall clock 受外部 API 影响**：serper / jina 网络抖动可掩盖真实墙钟改善。优先信任 turn 数与 tokens；若 wall 是关键结论指标（如 Edit 1-4 N=5 实验），需 5/5 单调击败 baseline 才能拒绝零假设。
8. **L4 工具组合解码依赖 log 字符串**：日志格式变化会让 `Connecting to server` 正则失效。回归测试时同时加 schema 检查。
9. **区分"低频合法路径"与"高频失控行为"**：N=5 中 1/5 出现的"id '1' 补查支"是 prompt 设计内允许的合法路径；同一 run 上叠加的 plan dups 才是真 bug。一次 outlier run 可能混合 1 个合法决策 + 1 个真 bug，必须拆开分析，不能整体打成"失败 run"。

---

## 八、扩展方向

- 把脚本 2+3 合并为 `scripts/trajectory_diff.py`，输出 markdown 格式的对照表
- 给 main agent 增加同一指标统计（当前主要看 worker，main 仅看是否 fan-out）
- 接入 `MetricsMiddleware`（已就绪）的 `tool_calls_per_turn` 输出，离线脚本与在线指标对齐
- 多任务 batch 跑：建一个 fixture set，CI 跑 baseline 复测，回归直接 fail
