# Batch Question Generation & Manual Review Pipeline

> 本文档记录 2026-05-12 关于"如何系统性验证 QaAgent 生成问题质量"的讨论与最终实现。
> 目标：以 156 篇微生物学论文为底料，先抽 9 篇做生成 + 人工 review pilot，
> 校准评判标准后，再决定下一阶段规模。
>
> **更新历史**：
> - 2026-05-12 上午：§1-§8 搭建初版 pipeline，跑 9 篇 pilot
> - 2026-05-12 中午：§9 回填 pilot 诊断结果；§10 完成 v2 演进
>   （论文分级 / generation 倍数 / group 分组 / HTML 分页）
> - 2026-05-14：§11 v3 演进
>   （runs 目录按 group 分层 / sjl 标注分组 / abandoned 条目显示 / 外部 e2e 导入 /
>    AI 辅助标注 / High Quality 导出 / 独立 toggle 按钮）

---

## 章节索引

- §1-§8 ─ v1 pipeline 基建（随机 9 篇 pilot）
- §9 ─ Pilot 结果与诊断（已回填）
- §10 ─ **v2 演进**：分级 + 分组 + 容量提升 + 分页
- §11 ─ **v3 演进**：runs 目录分层 / 外部导入 / AI 辅助标注 / HQ 导出
- 附录 A ─ Review 判据快速参考
- 附录 B ─ 文件清单
- 附录 C ─ **关键参数集中索引**（便于微调）

---

## 1. 背景与目标

### 1.1 出发点

QaAgent 当前流程已稳定生成 EU-DAG → 子图采样 → LLM 生成 → 规则过滤 → Anti-Retrieval Gate → 六维 Rubric 评估。
最近完成的两项改动（Anti-Retrieval Judge 门控、Rewriter 强化）解决了"问题可被纯检索堆料"
和"改写质量低"的子问题，但还有更上位的问题没解决：

> **我们其实不知道"通过 Rubric"的问题，是不是真的好。**

Rubric 是系统内部的自我评估，存在自我循环风险：
- Rubric 设计本身有偏见，高分≠好问题
- Rubric 没有"可读性 / self-containment"这一维，可能漏评
- LLM 按 Rubric 优化，也不一定真正符合 Rubric 的意图

### 1.2 最终目标

收集 **~50 个高质量微生物学问题** → 喂给 Deep Research Agent → 生成高价值问答轨迹。

为达到这个目标，第一阶段（本文档范围）必须先解决：

1. **生成什么样的问题算"好"** — 在 Rubric 之上补一个人工评判层
2. **现有系统生成的问题里有哪些系统性问题** — 通过抽样统计找瓶颈

---

## 2. 评判框架（讨论收敛点）

### 2.1 一个核心切割：unambiguity ≠ understandability

> "如果人都读不懂那么模型看到也只会瞎答" — 用户最初的担忧

修正版：

- **你判断的是 unambiguity**（问题是否只有一种合理读法）
- **你判断不了的是 understandability**（外行能否理解）
- DR agent 是 LLM，handle 技术复杂度比人强；它怕的是歧义，不怕术语

**判据**：假设有个领域博士在旁边，他读完会不会问"你这是想问 A 还是问 B"？
- 不会 → 问题清晰，哪怕你看不懂
- 会  → 问题有歧义，要标记

### 2.2 review 维度表（最终版）

合并后保留 **4 个真正需要人工判断的维度**（F1/F2 几乎全自动；S1 是分类标签不扣分）：

| 维度 | 类型 | 选项 | 判断主体 |
|------|------|------|----------|
| **F1 内部引用泄漏** | 二元 | yes / no | 机器（regex） |
| **F2 上下文依赖指代** | 二元 | yes / no | 机器（regex） |
| **S1 问题结构** | 分类（不扣分） | 单一 / 递进 / 并列 | 人 |
| **S2 清晰度** | 三档 + unknown | OK / 边缘 / 有问题 / unknown | 人 |
| **S2 子标签**（可多选 + 其他） | tag | 整体歧义 / 实体缺上下文 / 依赖原文 / 其他 | 人 |
| **V1 探究感** | 三档 + unknown | 研究 / 混合 / 教科书 / unknown | 人 |
| **理由**（可选） | 文本 | 自由 | 人 |

**Einstein 判据**：「这一句能不能删掉而不损失科学具体性？」
- 能删 = 过度复杂
- 不能删 = 必要复杂

### 2.3 关于"多问题缝合"

最初把"多问题"列为扣分项。讨论后改为**分类标签**（S1）。理由：
- 循序渐进的问题或并列的子问题都是有效形式
- 有些 benchmark（如 MMLU-Pro、HumanEval）就是 multi-subquestion
- 当前不确定哪种结构更利于 DR agent，先观察分布，后续再判断

---

## 3. 实现总览

### 3.1 目录结构

```
ResearchFish/batch_review/
├── auto_checks.py                ← 5 个表层 check 的实现
├── batch_generate_questions.py   ← 批量驱动（9 篇 / 3 并发 / seed=42）
├── build_review_html.py          ← 单页 HTML 渲染器
├── import_e2e.py                 ← 外部 e2e 文件批量导入工具（§11.2）
├── migrate_group_dirs.py         ← 一次性目录迁移脚本（runs 扁平→分层）
├── generation_record.json        ← 持久化记录（断电重跑依据）
├── runs/
│   └── <group>/                  ← 每个 group 一个子目录（§11.1）
│       └── <paper_id>/
│           ├── all_questions.json               ← 复制自 QaAgent/e2e_passed_questions_*.json
│           ├── e2e_passed_questions_<ts>.json   ← 原始 e2e 输出文件（保留原名）
│           ├── run.log                          ← 完整 stdout+stderr（batch 生成时有）
│           └── run_metadata.json                ← 状态、起止时间、统计、group
└── review/
    ├── index.html                ← 单页 review 界面（数据内嵌）
    └── data/stats_dump.json      ← 统计指标 JSON
```

**当前 group 分布（2026-05-14）**：

| group | 篇数 | 来源 |
|-------|------|------|
| `sjl` | 14 | 从 run1/run2 中挑出交给 sjl 标注 |
| `run2_tier_S` | 12 | S 级论文批量生成 |
| `run1_random_seed42` | 1 | 原始随机 pilot（其余已移入 sjl） |
| `unfiltered_query` | 35 | 外部导入的化学方向论文 |

### 3.2 数据流

**路径 A：batch 生成**
```
output_clean/<paper_id>/
  ├── <paper_id>_hierarchy.json
  └── <paper_id>_paper_graph.json
                │
                ▼
   python -m batch_review.e2e_bounded_rewrite --input-dir <paper_id_dir>
                │  (子进程，完整 stdout 被 tee 到 run.log)
                ▼
   ResearchFish/QaAgent/e2e_passed_questions_<ts>.json
                │  (batch_generate_questions.py 按 paper_id 匹配并复制)
                ▼
   runs/<group>/<paper_id>/all_questions.json
   runs/<group>/<paper_id>/e2e_passed_questions_<ts>.json  ← 原始文件同时复制
```

**路径 B：外部 e2e 直接导入**
```
外部 e2e JSON 文件（目录或单文件）
                │
                ▼
   python import_e2e.py --src <目录> --group <group名> --apply
                │  (创建子目录、写 run_metadata.json、更新 generation_record.json)
                ▼
   runs/<group>/<paper_id>/all_questions.json
```

**渲染**
```
runs/<group>/<paper_id>/all_questions.json  (所有 completed + abandoned)
                │
                ▼
   python build_review_html.py
                │  (聚合所有 runs/，跑 auto_checks，渲染单页 HTML)
                ▼
   review/index.html   ← 浏览器打开
```

### 3.3 关键设计决策

| 决策 | 选择 | 理由 |
|------|------|------|
| 是否修改 e2e_test.py | 不改，作为子进程调用 | 用户要求"使用 e2e 的默认参数" |
| 并发模型 | ThreadPoolExecutor（IO-bound） | LLM 调用是阻塞 IO，线程足够 |
| 输出文件定位 | 按 `mtime > 启动时间` + `paper_id` 双重匹配 | 3 篇并发时同名前缀文件可能冲突 |
| 持久化记录 | 每篇完成立即原子写 JSON | 断电重跑要求 |
| HTML 结构 | 单页 + 数据内嵌 | file:// 协议可用，无需启动 server |
| review 状态保存 | localStorage + 手动 export JSON | 浏览器原生，无需后端 |
| Copy 上下文按钮 | 内嵌 `window.QUESTIONS` 全量 JSON | 任意卡片可直接查询完整数据 |

---

## 4. 自动检查（auto_checks.py）

### 4.1 实现的检查项

| 字段 | 判据 |
|------|------|
| `has_internal_ref` | regex `(ref\|claim\|evidence\|experiment\|mechanism\|assumption\|boundary\|formulation\|contrast\|open)_\d+` |
| `has_context_reference` | 中文：该研究/本文/这种方法/上述/前述 等；英文：this paper/this study/aforementioned 等 |
| `question_mark_count` | 计数 `?` + `？` |
| `conditional_clause_count` | regex `如果.*?(会不会\|是否\|能否)` 和英文等价模式 |
| `bilingual_format` | 同时满足：CJK 字符 ≥5 + ASCII 单词 ≥5 + 含 ` / ` 分隔符（后跟大写） |
| `char_length` | `len(text)` |
| `token_estimate` | CJK 字符 / 1.5 + ASCII 字符 / 4 |

### 4.2 派生指标

`derived_question_count(result)`：综合 `question_mark_count`、`conditional_clause_count`、
`bilingual_format` 估算问题数。bilingual 时除以 2（中英重复），≥2 个条件子句强制 ≥2 题。

---

## 5. 批量驱动（batch_generate_questions.py）

### 5.1 命令行接口

```powershell
# 默认：9 篇 / 3 并发 / seed=42
python batch_generate_questions.py

# 自定义采样
python batch_generate_questions.py --n 5 --concurrency 1 --seed 100

# 只重跑失败的
python batch_generate_questions.py --retry-failed

# 不执行，只看会跑哪些
python batch_generate_questions.py --dry-run
```

### 5.2 持久化逻辑

`generation_record.json` 结构：

```json
{
  "seed": 42,
  "created_at": "2026-05-12T10:00:00",
  "runs": {
    "<paper_id>": {
      "status": "running" | "completed" | "failed",
      "started_at": "...",
      "finished_at": "...",
      "elapsed_seconds": 163.0,
      "total_generated": 12,
      "total_final": 12,
      "total_passed": 3,
      "total_failed": 9,
      "output_path": "runs/<group>/<paper_id>/all_questions.json",
      "error": "..."
    }
  }
}
```

**断电重跑保证**：
- 每篇 paper 启动时立即写 `status=running`
- 完成或失败时立即写终态 + 详细信息
- 重启时跳过 `status=completed` 的 paper
- 使用 `tmp + replace` 实现原子写

### 5.3 子图采样（无修改）

并发 worker 内部调用子进程：

```python
subprocess.Popen(
    [sys.executable, "-m", "QaAgent.e2e_test", "--input-dir", input_dir],
    cwd=ResearchFish/,
    stdout=PIPE, stderr=STDOUT,
    env={..., "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"},
)
```

stdout 实时按行 tee 到 `runs/<group>/<paper_id>/run.log`，保留 banner、tool call、Rubric detail 等所有信息。

### 5.4 输出文件定位

e2e 脚本默认把 JSON 写到 `QaAgent/e2e_passed_questions_<ts>.json`，文件名只有时间戳没有 paper_id。
3 篇并发时可能并存多个新文件。定位方式：

```python
for p in sorted(QA_OUTPUT_DIR.glob("e2e_passed_questions_*.json"),
                key=lambda x: x.stat().st_mtime, reverse=True):
    if p.stat().st_mtime < started_real - 5:
        continue   # 早于本次启动，肯定不是这个 worker 的
    data = json.loads(p.read_text())
    if data.get("paper_id") == paper_id:
        return p   # 同时满足 mtime + paper_id 双重条件
```

---

## 6. HTML 界面（build_review_html.py + 内嵌 CSS/JS）

### 6.1 布局

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ TopBar: 标题 / Reviewed: x/y / Export→JSON / [group▼] Export HQ→JSON /      │
│         Import / Hide Review / Hide AI / Toggle Stats / Show all papers      │
├──────────────┬───────────────────────────────────────────────────────────────┤
│              │ 📊 Global stats (all groups)                                  │
│ Sidebar      │   [Totals] [By group] [By strategy] [By dimension] …         │
│ ▼ sjl        │ 📂 sjl  /  📂 run2_tier_S  /  📂 unfiltered_query  …        │
│   - paper_1  ├───────────────────────────────────────────────────────────────┤
│   - paper_2  │ Paper: <paper_id>  [group badge]  [abandoned badge?]          │
│ ▼ run2_…     │   paper-stats-summary                                         │
│   - paper_3  │   ┌──────────────────────────────────────────┐                │
│   …          │   │ Question Card                            │                │
│              │   │  [header + 📋 Copy btn]                  │                │
│              │   │  [Q text]                                │                │
│              │   │  [Scores] [Anti-Retr.] [Auto checks]     │                │
│              │   │  [Meta] [Subgraph]                       │                │
│              │   │  ── Your review (可 Hide) ──             │                │
│              │   │  [整体判断] [S1] [S2] [V1]               │                │
│              │   │  ── AI 辅助 (可 Hide) ──                 │                │
│              │   │  [📋 Step1] [📋 Step2]  ⭐选入HQ        │                │
│              │   │  [rewrite_text_cn textarea]              │                │
│              │   │  [GPT reason textarea]                   │                │
│              │   └──────────────────────────────────────────┘                │
└──────────────┴───────────────────────────────────────────────────────────────┘
                                         ┌───────────────────────┐
                                         │ J/K next/prev · C copy│
                                         └───────────────────────┘
```

### 6.2 卡片信息密度

每张 question 卡片展示：

1. **Header**：qid · PASS/FAIL · 分数 · iter 号 · 采样策略 · rewrite 次数 · 📋 Copy 按钮
2. **Q 文本**：原文（高亮 + pre-wrap）
3. **Scores**：每维度分数 + 通过标记 + hard/warn 标签 + details；额外含 q_specific
4. **Anti-Retrieval**：是否 applicable / exploitable + multiplier + 完整理由文本
5. **Auto checks**：5 个 check 的结果 + 内部引用/上下文指代命中的具体串
6. **Metadata**：research_phase / target_dims / requires_computation / data_source / dominant_dims
7. **Subgraph**：种子节点 / 策略 / 深度 / 全部节点（dim+conf+text）+ 全部边 + 引用概要
8. **Review form**（可 Hide）：S1（3 项）/ S2（4 档 + 3 标签 + 其他 + 理由）/ V1（4 档 + 理由）
9. **AI 辅助区**（可 Hide）：📋 Step 1 评估 / 📋 Step 2 视角 / ⭐ 选入高质量 / `rewrite_text_cn` 粘贴区 / GPT reason 粘贴区

### 6.3 review 状态管理

```javascript
// 每次输入/勾选立即写 localStorage
localStorage["qa_review_state_v1"] = JSON.stringify({
  "q_xxx": {
    "verdict": "pass" | "fail" | "pending" | null,
    "s1": "single" | "progressive" | "parallel",
    "s2": "ok" | "edge" | "bad" | "unknown",
    "s2_tags": ["ambiguous", "missing_entity_context", ...],
    "s2_other": "自由输入",
    "s2_note": "理由",
    "v1": "research" | "mixed" | "textbook" | "unknown",
    "v1_note": "理由",
    "rewrite_text_cn": "粘贴自 Step 1 的增强版问题文本",
    "gpt_reason": "粘贴自 Step 2 的教授视角/机理分析",
    "hq_selected": true | false
  }
})
```

**Export → JSON**：下载完整 reviews JSON 到本地（备份 / 跨机器同步）
**Import**：上传之前导出的 JSON，合并到当前 state
**[group▼] Export HQ → JSON**：仅导出已勾选 `hq_selected` 的问题，可按 group 过滤，
输出格式兼容 `showcases/chemistry_filter_high_quality.json`（含 `source_question`、`rewrite_text_cn`、`anti_retrieval.GPT_reason`）
**Hide Review / Hide AI**：独立控制 "Your review" 和 "AI 辅助" 区块的显示

### 6.4 📋 Copy context 按钮

点击后调用 `buildCopyText(q)`，把当前 question 的全部上下文打包成中文 prompt 复制到剪贴板：

```
请帮我评估下面这个学术问题的质量...

=== 问题文本 ===
<原文>

=== 元数据 ===
来源论文 / question_id / 迭代 / 策略 / 改写次数 / 阶段 / 目标维度 / 计算需求

=== 系统判定结果 ===
通过/分数 + 6 维 Rubric 详情（含 hard/warn 标记和 details）+ q_specific

=== Anti-Retrieval 判定 ===
exploitable + 理由

=== 来源子图 ===
种子/策略/深度/节点数/边数 + 每个节点的 dim/conf/text + 每条边 + citation 概要

=== 请评估 ===
1. 这个问题的清晰度如何？是否存在歧义？
2. 命名实体是否给了足够的上下文？
3. 在该领域是 trivial 还是有研究价值？
4. 建议如何改进？
```

直接贴给 ChatGPT/Claude 等 AI 就能得到针对性评估，弥补 review 者非领域专家的盲区。

**反馈**：按钮变绿色 "✓ Copied"，1.5 秒后复原。
**快捷键 `C`**：复制当前 J/K 聚焦的卡片。

### 6.5 数据嵌入

完整 question 数据（含子图、scores、citations）以 JSON 形式嵌入 HTML：

```html
<script type="application/json" id="questions-data">
{"q_xxx": {全量字段, "_paper_id": "..."}, ...}
</script>
<script type="application/json" id="paper-groups-data">
{"<paper_id>": "<group>", ...}
</script>
<script>
  const QUESTIONS    = JSON.parse(document.getElementById("questions-data").textContent);
  const PAPER_GROUPS = JSON.parse(document.getElementById("paper-groups-data").textContent);
</script>
```

JSON 内的 `</` 被替换为 `<\/` 防止意外终止 script 标签。
`PAPER_GROUPS` 用于 Export HQ 时按 group 过滤。

### 6.6 统计计算

**全局统计 + 单篇统计**（两层）。指标维度：

- `totals`: generated / final / passed / failed
- `by_strategy`: 每种采样策略的 count / passed / pass_rate / avg_overall
- `by_dimension`: 每个 Rubric 维度的 n / avg_score / pass_rate
- `by_iteration`: 每个迭代轮次的 count / passed / pass_rate
- `anti_retrieval`: applicable_rate / exploitable_rate
- `research_phase`: 各 phase 的问题数
- `auto_checks`: internal_ref_rate / context_ref_rate / bilingual_rate / multi_question_rate / avg_char_length

单篇额外展示 `dimension_profile`（论文整体的 EU 维度分布）。

---

## 7. 使用流程

### 7.1 首次运行

```powershell
cd ResearchFish\batch_review

# 1) 生成 9 篇（约 30 分钟，3 并发，断电可重跑）
python batch_generate_questions.py

# 2) 渲染 HTML
python build_review_html.py

# 3) 浏览器打开
start review\index.html
```

### 7.2 增量运行

```powershell
# 跑过的 paper 不会重复
python batch_generate_questions.py --n 9    # 加 9 篇新的
python build_review_html.py                  # 重新渲染（自动包含所有已完成 paper）
```

### 7.3 重跑失败

```powershell
python batch_generate_questions.py --retry-failed
```

### 7.4 外部 e2e 文件导入

```powershell
cd ResearchFish\batch_review

# 预览（不写入）
python import_e2e.py --src <目录或单个json> --group <group名>

# 实际导入
python import_e2e.py --src runs\unfiltered_query --group unfiltered_query --apply

# 导完重新生成网页
python build_review_html.py
```

导入后自动创建 `runs/<group>/<paper_id>/` 子目录结构并更新 `generation_record.json`。

### 7.5 review 操作

1. 浏览器打开 `review/index.html`
2. 用 `J/K` 切换问题；`C` 复制上下文到剪贴板
3. 勾选 S1/S2/V1，写理由
4. 顶部 `Export → JSON` 备份 review 结果
5. 关闭浏览器，状态在 localStorage 保留；下次打开继续

### 7.6 AI 辅助标注 + High Quality 导出

**标注流程**（每张卡片底部 AI 辅助区）：

1. 点 **📋 Step 1 评估** → 自动填入问题文本的评估 prompt → 复制到剪贴板 → 贴给 GPT/Claude
2. 点 **📋 Step 2 视角** → 复制跟进 prompt（在同一会话中继续）
3. 把 Step 1 返回的**增强版问题**粘贴进 `rewrite_text_cn` 输入框
4. 把 Step 2 返回的**教授视角/机理分析**粘贴进 GPT reason 输入框
5. 勾选 **⭐ 选入高质量**（卡片变绿框标记）

**导出高质量问题**：

```
顶栏 [group 下拉选择] → [Export HQ → JSON]
```

- 下拉可选 `全部 group` 或某个具体 group（如 `sjl`、`unfiltered_query`）
- 只导出已勾选 `hq_selected` 的问题
- 输出文件名：`high_quality_<group>_<date>.json`
- 输出格式兼容 `showcases/chemistry_filter_high_quality.json`：

```json
[{
  "source_question": "@<paper_id>.json (<qid>)",
  "source_original":  "@<paper_id>.json (<qid>-original)",
  "question": {
    "question_id": "...",
    "text": "...",
    "rewrite_text_cn": "...",   ← 紧跟 text 之后
    "original_text": "...",
    ...
    "anti_retrieval": {
      ...,
      "GPT_reason": "..."
    }
  }
}]
```

---

## 8. 已知问题 / 注意事项

### 8.1 冒烟测试残留

冒烟测试在 `runs/s41467-018-06305-y/` 留下了一篇假数据，并写入了 `generation_record.json`。
正式跑 9 篇之前应清理：

```powershell
Remove-Item "ResearchFish\batch_review\generation_record.json"
Remove-Item -Recurse "ResearchFish\batch_review\runs\s41467-018-06305-y"
Remove-Item "ResearchFish\batch_review\review\index.html"
```

或者直接保留（按 seed=42 抽出的 9 篇不包含 s41467-018-06305-y，所以不会冲突；
只是 HTML 会显示 10 篇而非 9 篇）。

### 8.2 e2e 输出文件污染

每次 e2e 运行会在 `ResearchFish/QaAgent/` 留下 `e2e_passed_questions_<ts>.json`。
batch 脚本只复制不删除。长期累积建议定期清理：

```powershell
Get-ChildItem "ResearchFish\QaAgent" -Filter "e2e_passed_questions_*.json" |
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-7) } |
  Remove-Item
```

### 8.3 review 结果与代码同源

review 结果只在浏览器 localStorage 和 export 出来的 JSON 文件中。
**建议每次 review 一段时间后 Export 一次**，否则换机器/清浏览器缓存会丢。

### 8.4 大批量（156 篇）的实际可行性

按当前实现：
- 9 篇 × ~10 分钟 = ~30 分钟（3 并发）
- 156 篇 × ~10 分钟 / 3 并发 ≈ **8-9 小时**生成

假设每篇 ~12 题，156 篇产生 ~1900 题。按 1 分钟/题 review 也要 **30+ 小时**。
所以本 pilot 用 9 篇先校准评判标准，后续策略：

- **方案 B（推荐）**：156 篇全跑，但 review 只看 passed (~400 题) + 10% 抽样 reject (~190 题)
- **方案 C**：每篇先快扫整组（30 秒），有戏的再深入打分

待 pilot 完成后再决定。

---

## 9. Pilot 结果与诊断（2026-05-12 上午）

### 9.1 跑通 9 篇的硬数字

| 维度 | 数字 |
|------|------|
| 完成 | 9/9 |
| 总耗时 | 13:27 (3 并发) |
| Generated 总题数 | 63 |
| Passed 总题数 | 9 |
| **Pass rate** | **14.3%** |
| 分布偏态 | 9 题 passed 集中在 4 篇论文（biofilms=3, s41586=4, Chlorination=1, PMC12907563=1） |

### 9.2 控制台 review HTML 暴露的真实瓶颈

最初猜测："mechanism/claim 节点少导致难采子图"——**这个判断错了**。
基于 9 篇 run.log + Rubric 维度统计的真实因果链：

1. **Anti-retrieval gate 100% applicable / 0% exploitable** — Rewriter 一次未触发，前轮的改写不是问题。
2. **采样策略两极分化**：
   - `bfs` (22% pass) + `entropy_driven` (28% pass) 撑起全部 passed
   - `dimension_cover` (0%) + `citation_anchored` (0%) 浪费 27/63 = 43% 生成预算
3. **Rubric 真正卡点（按 n 看）**：
   - `structure_alignment` 100% pass（不卡）
   - `counterfactual_robustness` 85% pass（不卡）
   - `mechanism_alignment` n=21, **24% pass**
   - `boundary_alignment` n=16, **19% pass**
   - n<63 说明只在题目主动声称 target 该维度时才评——意味着 LLM **自我声称 target 但 Rubric 锚点不匹配**
4. **真正的产出预测因子是 EU 图节点结构**：
   - `formulation ≥ 1` OR `boundary ≥ 2` ⟺ passed > 0（9 篇 9/9 准确）
   - 这是 §10 引入论文分级的依据

### 9.3 用户决策

- **不动** anti-retrieval gate（数据证明它没参与误判）
- **不动** Rubric 维度（保留 6 维，先 review 校准后再决定是否加"可读性"）
- **保留双语 49%**（设计意图：方便用户对照中英审阅）
- **不重跑 0-passed 论文**（待 §10 的分级筛掉低产论文）
- **review 优先级**：passed 9 题 + 0% 策略产出 27 题 + mechanism/boundary fail 29 题

---

## 10. 演进 v2：分级 + 分组 + 容量提升 + 分页（2026-05-12 下午）

§9 决策直接驱动以下 4 块改造，目标：**用更少的论文跑出更多有效 passed 题**。

### 10.1 EU 图驱动的论文分级（`grade_papers.py`）

无 LLM 调用，纯读 `output_clean/<paper_id>/<paper_id>_hierarchy.json` 的
`statistics.units_by_dimension`。

**规则**（基于 9 篇 pilot 归纳，9/9 准确预测 passed > 0）：

```
S: (formulation >= 3) OR (boundary >= 3) OR (formulation >= 1 AND boundary >= 2)
A: (formulation >= 1) OR (boundary >= 2)
B: (mechanism >= 2) AND (total_nodes >= 13)
C: remainder
```

**productivity score**（仅用于 tier 内排序，不参与分级判定）：

```
score = formulation*1.5 + boundary*1.0 + assumption*0.5 + mechanism*0.3 + claim*0.2
```

**156 篇全集分级结果**：

| Tier | 篇数 | 占比 | 预期产出 |
|------|------|------|----------|
| S | 55 | 35.3% | ~3 passed/篇 |
| A | 48 | 30.8% | ~1 passed/篇 |
| B | 16 | 10.3% | 0-1 passed/篇 |
| C | 37 | 23.7% | ~0 passed/篇 |

**输出**：`paper_tiers.json`（含 `rankings`、`tier_distribution`、`tier_rule`、`score_formula`），按 score 降序，每篇含完整维度计数。

**用法**：

```powershell
python grade_papers.py             # 扫所有论文 → paper_tiers.json
python grade_papers.py -v          # 详细模式
python grade_papers.py -o other    # 自定义输出
```

### 10.2 生成倍数提升（target=16, per-step=5）

#### Bug 链

最初只改了 `e2e_test.py:732` 的 `min(2)→min(5)` 和 `target_questions=8→16`，
跑出来 gen 依然是 8。**真正的卡点在 `planner.py:149`**：

```python
# planner.py 原版
questions_for_this = strategy_quotas.get(strategy, max(
    1, target_questions // len(selected_strategies)
))
questions_for_this = min(2, max(1, questions_for_this))   # ← 这里硬卡 2
```

不管 `target=16` 还是分配到的 quota=4，进入这行后被砍到 **2**。
所以 `e2e_test.py:min(5, ...)` 拿到的 `gen_step.params["max_questions"]` 永远是 2，`min(5, 2)=2`。

#### 修复（4 处）

| 文件 | 行 | 原值 | 新值 |
|------|----|------|------|
| `e2e_test.py` | 307 | `target_questions=8` | **16** |
| `e2e_test.py` | 391 | `target_questions=8` | **16** |
| `e2e_test.py` | 732-737 | `min(2, …)` | **`min(5, …)`** |
| `planner.py` | **149** | `min(2, …)` | **`min(5, …)`** ← 真正卡点 |

#### 预期效果

- target=16 / 4 策略 = 平均 quota 4 题/策略
- `min(5, quota)` 让 quota=5 通过，quota=4 通过，等等
- gen/篇：**8 → ~16**
- 用时/篇：**~280s → ~400-500s**

### 10.3 实验分组（`batch_generate_questions.py` 改造）

#### 设计

每个 group = 一次"审阅实验"。命名带 round 序号 + 模式语义：

- `run1_random_seed42` — 原 9 篇随机 pilot（已完成）
- `run2_tier_S` — S 级 55 篇（可分次跑完，同 group 跨多次 invocation）

#### 关键点

1. **group 内可分次** — 这次 9 篇，下次同 group 再 9 篇，自动跳过已完成的
2. **跨 group 不重跑** — 已完成 paper（不管哪个 group）跳过
3. **legacy 一次性迁移** — 启动时自动给所有无 `group` 字段的旧记录打 `run1_random_seed42` 标签（幂等，重复调用无副作用）

#### 新增 CLI

```powershell
# tier 模式：固定按 paper_tiers.json 分数降序
python batch_generate_questions.py --tier S --n 9            # group 默认 run2_tier_S
python batch_generate_questions.py --tier S --n 99           # 一次跑完整个 S 级

# 自定义 group
python batch_generate_questions.py --tier S --n 9 --group my_label

# 原 random 模式仍可用
python batch_generate_questions.py --n 9 --seed 42           # group 默认 run1_random_seed42
```

#### 数据结构变化

`generation_record.json` 的每条 `runs[<paper_id>]` 现在含 `group` 字段：

```json
{
  "runs": {
    "PMC12892740": {
      "status": "completed",
      "group": "run1_random_seed42",   // 新增
      ...
    }
  }
}
```

每篇的 `runs/<group>/<paper_id>/run_metadata.json` 也同步带 group。

### 10.4 HTML 升级（`build_review_html.py` 改造）

针对 §9 暴露的 review UX 痛点 + DOM 规模问题。

#### 10.4.1 每个 group 独立全局统计

```
📊 Global stats (all groups)         ← 跨所有 group 的聚合
  └ Totals · By group · By strategy · By dimension · By iteration · …
📂 run1_random_seed42                 ← 仅 run1 的完整 7 个卡片
📂 run2_tier_S                        ← 仅 run2 的完整 7 个卡片
<paper sections>
```

- 每个 stats 区块标题可单独点击折叠（cursor 自动变 pointer，折叠时尾部出现 ▶）
- 顶栏 **Toggle Global Stats** 一键同步折叠/展开所有 stats 区块
- per-group 区块有左边淡紫色边线、等宽字体标题，视觉上和 "all groups" 区分

#### 10.4.2 侧边栏按 group 分块

```
Papers (12)
┌──────────────────────────────────────┐
│ ▼ run1_random_seed42   9p · 9/63     │  ← 点击折叠
│   ├ 10.1101_575449       0/6  ...    │
│   └ ...                              │
│ ▼ run2_tier_S          3p · 5/24     │
│   ├ AI for Microbiology  3/8         │
│   └ ...                              │
└──────────────────────────────────────┘
```

- 当前选中的论文有紫色高亮
- 切换论文时自动展开它所属的 group

#### 10.4.3 paper section 标题加 group 徽章

```
PMC12892740  [run1_random_seed42]
AI for Microbiology  [run2_tier_S]
```

#### 10.4.4 按 paper 分页（关键性能修复）

**问题**：12 篇时 HTML = 1.37 MB，87 张卡片 + **957 个 radio/checkbox** 一次性 layout/paint，打开会卡顿。推算 64 篇全集时 ~7 MB / ~450 卡片 / ~5000 inputs，会非常卡。

**修复**：默认只渲染当前选中那一篇 paper，其他 `paper-section` 全部 `display:none`（DOM 还在但不参与 layout/paint）。

- 打开页面 → 自动激活第一篇 paper（或 URL hash 指定的那篇）
- 点侧边栏论文 → 切换（`hashchange` 驱动，无需重载）
- J/K 导航只在当前可见 paper 内（切换 paper 时焦点重置）
- 顶栏 **Show all papers** 按钮作为逃生出口（强制渲染全部，慢但能跨论文浏览）

#### 10.4.5 stats 计算函数复用

把原 `_render_global_stats` 拆成：

```python
_build_stat_blocks(g, include_by_group=True)  # 返回 6-7 个 stat 卡片 HTML
_render_stats_section(title, g, ...)           # 包装成可折叠 section
_render_global_stats(g)                        # all-groups 版本
_render_per_group_stats(batches, all_checks)   # 每个 group 一个 section
```

per-group section 内不渲染 "By group" 卡片（自己就一个 group，冗余）。

### 10.5 当前进度（2026-05-12 中午）

| group | papers | gen | passed | pass rate | 说明 |
|-------|--------|-----|--------|-----------|------|
| run1_random_seed42 | 9 | 63 | 9 | **14.3%** | 旧参数（target=8） |
| run2_tier_S | 3 | 24 | 5 | **20.8%** | §10.2 修 planner.py 前的 3 篇，仍 gen=8 |
| **小计** | 12 | 87 | 14 | 16.1% | |

run2_tier_S 待重跑：6 篇 Ctrl+C 失败（exit code 3221225786 = `STATUS_CONTROL_C_EXIT`），需要 `--retry-failed`。修完 `planner.py:149` 后 retry 的 6 篇预期 gen ≈ 16/篇。

### 10.6 数据可比性注意事项

`run2_tier_S` 内部会出现两类数据：

| 子集 | 篇数 | gen/篇 | 来源 |
|------|------|--------|------|
| 早期 3 篇 | 3 | ~8 | planner.py:149 修复前 |
| 后续 N 篇 | ≥6 | ~16 | planner.py:149 修复后 |

分析时建议按 `metadata.gen_count` 或单篇 `total_generated` 区分对待。
如果要严格可比，可以删除 generation_record.json 里这 3 条 + 对应 `runs/` 目录后重跑——但会浪费 ~15 分钟 LLM 调用，不推荐。

---

## 11. 演进 v3：runs 分层 / 外部导入 / AI 辅助标注 / HQ 导出（2026-05-14）

### 11.1 runs 目录按 group 分层

**变更前**：`runs/<paper_id>/`（扁平）
**变更后**：`runs/<group>/<paper_id>/`（按 group 分子目录）

影响的代码：
- `batch_generate_questions.py`：`paper_run_dir = RUNS_DIR / group / paper_id`
- `build_review_html.py`：`path = RUNS_DIR / group / paper_id / "all_questions.json"`
- `generation_record.json` 的 `output_path` 字段同步更新

迁移工具：`python migrate_group_dirs.py --apply`（幂等，可重复运行）

**sjl 分组**：从 run1/run2 中挑出 14 篇交给 sjl 标注，`SJL_PAPERS` 集合硬编码在 `migrate_group_dirs.py` 中。

### 11.2 外部 e2e 文件导入（`import_e2e.py`）

针对他人生成并交付的 e2e JSON 文件，无需重跑 QaAgent，直接导入到 runs 结构：

```powershell
python import_e2e.py --src <目录或文件> --group <group名> --apply
python build_review_html.py
```

脚本行为：
- 扫描源目录的直接子 JSON 文件（不递归，避免重复导入已转换目录）
- 从文件内读取 `paper_id`（不依赖文件名）
- 创建 `runs/<group>/<paper_id>/` 目录，写入 `all_questions.json`、原始文件名副本、`run_metadata.json`
- 原子更新 `generation_record.json`
- 已有条目显示 `↺ overwrite`，新条目显示 `✚ new`

### 11.3 abandoned 条目显示

`build_review_html.py` 原来只加载 `status == "completed"` 的论文。
现改为同时加载 `abandoned`，并在 sidebar 条目和 paper section 标题上显示黄色 **abandoned** badge。

`PaperBatch` 新增 `status: str` 字段；`load_paper_batch` 接受 `status` 参数。

### 11.4 AI 辅助标注区（每张问题卡片）

每张卡片底部新增绿色区块，包含：

| 元素 | 功能 |
|------|------|
| 📋 Step 1 评估 | 把问题文本填入长程任务筛选 prompt，复制到剪贴板 |
| 📋 Step 2 视角 | 复制"教授视角"跟进 prompt |
| ⭐ 选入高质量 | 勾选后卡片加绿框，写入 localStorage `hq_selected` |
| rewrite_text_cn | 粘贴 Step 1 增强版文本 |
| GPT reason | 粘贴 Step 2 机理/视角文本 |

状态实时写入 localStorage，Export → JSON 一并备份。

### 11.5 Hide Review / Hide AI 独立 toggle

顶栏两个独立按钮：
- **Hide Review** ↔ **Show Review**：控制所有卡片的 `.review-form` 显示
- **Hide AI** ↔ **Show AI**：控制所有卡片的 `.ai-assist` 显示

### 11.6 Export HQ → JSON（带 group 过滤）

顶栏新增 group 下拉 + Export HQ 按钮：

- 下拉选项：`全部 group` + 所有已加载 group（从 `PAPER_GROUPS` 数据生成）
- 只导出 `hq_selected = true` 的问题，可按 group 过滤
- 输出文件名带 group 标记：`high_quality_<group>_<date>.json`
- 导出的 question 对象中 `rewrite_text_cn` 紧跟 `text` 字段之后（保持字段顺序）

---

## 附录 A：评判判据快速参考

**你 review 的判据来自一个化学博士的视角**：

| 看到 | 怎么判 |
|------|--------|
| 一个问题塞了 2-3 个 "?" | S1 = 并列（或递进），不扣分 |
| 问题里出现 `ref_9` 或 `claim_3` | F1 命中，机器已标 |
| 问题用了"该研究" | F2 命中，机器已标 |
| 抛出一串 PDB ID 没说是什么 | S2 子标签：实体缺上下文 |
| 看不出主问题是 A 还是 B | S2 = 有问题，子标签：整体歧义 |
| 必须读过原论文才知道在问什么 | S2 = 边缘 / 有问题，子标签：依赖原文 |
| 你看不懂但博士应该能看懂 | S2 = OK，V1 = unknown |
| 中英双语缝合 | 机器已标 bilingual，你看是否影响清晰度 |

**对 V1 探究感的直觉判断**：

| 看到 | 大概是 |
|------|--------|
| "X 在该论文里是什么" | textbook |
| "如果改变 Y，会不会观察到 Z" | research |
| "X 在该领域的现状如何" | textbook（综述能答） |
| "比较 A 和 B 的机制差异" | mixed → research（取决于具体性） |
| "为什么作者选择 A 而不是 B"  | research |
| 含反事实/边界探索的明确假设 | research |

---

## 附录 B：相关文件清单

| 文件 | 作用 |
|------|------|
| `batch_review/auto_checks.py` | 5 个表层 check + 派生指标 |
| `batch_review/grade_papers.py` | **EU 图驱动的论文分级** (§10.1)，无 LLM，输出 `paper_tiers.json` |
| `batch_review/batch_generate_questions.py` | 批量驱动 + 持久化记录 + tier/group 支持 (§10.3) |
| `batch_review/build_review_html.py` | HTML 渲染（含 CSS + JS，分组/分页/统计/AI辅助/HQ导出） |
| `batch_review/import_e2e.py` | **外部 e2e 文件批量导入** (§11.2)，支持目录或单文件，--apply 执行 |
| `batch_review/migrate_group_dirs.py` | **一次性迁移**：runs 扁平结构 → `runs/<group>/` 分层结构 |
| `batch_review/paper_tiers.json` | **156 篇论文 S/A/B/C 分级 + score 排名** |
| `batch_review/generation_record.json` | 全局持久化记录（每条含 `group`、`output_path` 字段） |
| `batch_review/runs/<group>/<paper_id>/all_questions.json` | 复制自 e2e 输出（标准化文件名） |
| `batch_review/runs/<group>/<paper_id>/e2e_passed_questions_<ts>.json` | 原始 e2e 输出（保留时间戳文件名） |
| `batch_review/runs/<group>/<paper_id>/run.log` | 完整 stdout/stderr（batch 生成时产生） |
| `batch_review/runs/<group>/<paper_id>/run_metadata.json` | 单篇元数据（status / group / elapsed / 统计） |
| `batch_review/review/index.html` | 单页 review 界面（按 group + 分页 + AI辅助 + HQ导出） |
| `batch_review/review/data/stats_dump.json` | 统计 JSON dump（含 by_group） |
| `batch_review/showcases/chemistry_filter_high_quality.json` | **HQ 导出目标格式示例** |
| `QaAgent/e2e_test.py` | E2E 主流程（target_questions=16, per-step=5）|
| `QaAgent/planner.py` | 步骤规划（quota cap=5）|

## 附录 C：关键参数集中索引

便于以后微调时不用全文搜索：

| 参数 | 位置 | 当前值 | 影响 |
|------|------|--------|------|
| target_questions | `e2e_test.py:307, 391` | **16** | 目标题数，决定 quota 分配 |
| max_questions_this_step | `e2e_test.py:732-737` | **min(5, …)** | e2e 层单步上限 |
| max_questions per strategy | `planner.py:149` | **min(5, …)** | planner 层单策略上限（**真正卡点**）|
| pass_threshold | `e2e_test.py:458` | 0.80 | Rubric 通过阈值 |
| Rubric weights | `e2e_test.py:459-466` | 6 维 0.8-1.2 | 各维度权重 |
| SubgraphSampler seed | `e2e_test.py:545` | 42 | 子图采样种子 |
| ContextManager 上限 | `e2e_test.py:448` | tokens=6000, turns=20 | 上下文 |
| tier 阈值 | `grade_papers.py` 顶端常量 | 见 §10.1 | 分级规则 |
| productivity score 权重 | `grade_papers.py:W_*` | 见 §10.1 | 同 tier 内排序 |
| LEGACY_GROUP | `batch_generate_questions.py` | `"run1_random_seed42"` | 老记录迁移用 |
| DEFAULT_TIER_GROUP | `batch_generate_questions.py` | `"run2_tier_S"` | 不指定 `--group` 时的 tier 模式默认值 |
