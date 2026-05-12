# output_new 流水线补全与质量分析

> 记录时间：2026-05-09  
> 涉及目录：`output_new/`（177 篇）、`output_graphs/`、`output_clean/`（过滤后 156 篇）  
> 新增脚本：`batch_infer/batch_fill_paper_graph.py`、`batch_infer/create_filtered_output.py`

---

## 1. 背景

`output_new/` 目录存放经过多步流水线处理的论文数据。每篇论文的完整处理链为：

```
Step 2  Gemini EU 抽取        → {stem}_epistemic_units.json
Step 3  Claude 审校           → {stem}_review_claude.json
Step 4  GPT 修正              → {stem}_epistemic_units_corrected.json
Step 5  层级关系构建           → {stem}_hierarchy.json
Step 6  完整图谱构建           → {stem}_paper_graph.json
```

本次工作时，`output_new/` 中所有 177 篇论文均已完成 Step 5（存在 `_hierarchy.json`），但仅 **37 篇**已完成 Step 6（存在 `_paper_graph.json`），**140 篇**缺失 `_paper_graph.json`。

---

## 2. 数据目录结构

| 目录 | 内容 | 说明 |
|------|------|------|
| `output_new/{paper}/` | `_hierarchy.json`、`_paper_graph.json`（部分） | Step 5/6 输出 |
| `output_graphs/{paper}/` | `_v2_graph_Final.json` 或 `_v1_graph.json` | citation graph，Step 6 的第二输入 |
| `output_align/{paper}/vlm/` | `_epistemic_units_corrected.json` 等 | Step 2–4 中间产物 |
| `parsed_papers/{paper}/vlm/` | 原始 PDF 解析结果 | Step 1 输出 |
| `output_clean/` | 过滤后 156 篇 | 本次新建，只含质量合格论文 |

> **citation graph 命名规则**：Step 6 所需的引用图文件存放在 `output_graphs/` 而非 `output_new/`，命名为 `_v2_graph_Final.json`（优先）或 `_v1_graph.json`，与 `build_paper_graph.py` 的 `load_citation_graph()` 接口兼容。

---

## 3. Hierarchy 质量分析（全量 177 篇）

### 3.1 总体分布

| 类别 | 数量 | 占比 | 处理建议 |
|------|------|------|---------|
| ✅ 正常（units≥4，edges>0，孤立率<50%） | 145 | 81.9% | 直接补全 paper_graph |
| ⚠️ 高孤立率（units≥4，edges>0，孤立率≥50%） | 11 | 6.2% | 可接受，补全 paper_graph |
| ❌ 空文件（units=0） | 17 | 9.6% | 根因在 PDF 解析，需重做 |
| ❌ 无边（units>0，edges=0） | 3 | 1.7% | EU 单一或 hierarchy builder 失败 |
| ❌ 极少 EU（units=1–3） | 1 | 0.6% | 内容不足，跳过 |

### 3.2 EU 数量分布

```
0        ████████████        17 篇 ( 9.6%)
1–3      │                    1 篇 ( 0.6%)
4–7      ██                   3 篇 ( 1.7%)
8–11     ███████████████     19 篇 (10.7%)
12–15    ██████████████████████████████  62 篇 (35.0%)  ← 最集中
16–19    █████████████████████████████   57 篇 (32.2%)
20–29    ████████████        16 篇 ( 9.0%)
30+      █                    2 篇 ( 1.1%)
```

均值 13.8，中位数 15，最大 31。

### 3.3 Dimension 全局分布

| Dimension | 数量 | 占比 |
|-----------|------|------|
| evidence | 477 | 19.5% |
| claim | 410 | 16.8% |
| experiment | 372 | 15.2% |
| boundary | 286 | 11.7% |
| contrast | 255 | 10.4% |
| assumption | 226 | 9.3% |
| open | 203 | 8.3% |
| mechanism | 154 | 6.3% |
| formulation | 59 | 2.4% |

---

## 4. 问题根因分析

### 4.1 空文件（units=0）的 17 篇 — 根因：PDF 章节识别失败

**失败链条：**

```
PDF 解析 (VLM)
  └─→ restored_sections.json
        found_count = 1（只找到 AUTHOR CONTRIBUTIONS 或 ACKNOWLEDGEMENTS）
        missing_sections = [ABSTRACT, INTRODUCTION, RESULTS, DISCUSSION, ...]
              ↓ 无实质内容
        EU 抽取 → units = []
              ↓
        hierarchy → units=[], edges=[]
```

全部 17 篇模式一致：`found_count ≤ 2`，核心正文章节全部缺失。**问题根源在 VLM 章节识别（`restore_ocr_sections`），不是 EU 抽取本身的 bug。**

<details>
<summary>17 篇空文件列表</summary>

```
10.1101_2020.08.28.271171
Antibiotic Resistance Microbiology Dataset (ARMD)_ A Resource for Antimicrobial Resistance from EHRs
Gut microbiota and eye diseases_ a bibliometric study and visualization analysis
Metagenomic approach for exploration of antimicrobial resistance in uncultivated microbiota
Organization of the bacterial nucleoid by DNA-bridging proteins and globular crowders
PMC12833882
PMC12834425
PMC12835382
PMC12848373
PMC12858188
PMC12888778
PMC12894283
Perspectives in clinical microbiology for combating multi-drug resistant bacterial infections_ 2024_2025
The Influence of Motility on Bacterial Accumulation in a Microporous Channel
The current increase and future perspectives of the microbial pesticides market in agriculture_ the Brazilian example
Tools to study microbial iron homeostasis and oxidative stress_ current techniques and methodological gaps
s41586-024-07574-y
```
</details>

### 4.2 无边（edges=0）的 3 篇 — 两种子原因

| 论文 | units | 维度分布 | 根因 |
|------|-------|---------|------|
| `s41586-024-08313-z` | 16 | 全是 experiment | EU 只抽到 MATERIAL AND METHODS，节点同质，无跨维度关系 |
| `s41586-024-08440-7` | 5 | 全是 experiment | 同上 |
| `Review of the Microbiological Diagnostic Approaches of COVID-19` | 11 | 多维度正常 | hierarchy builder LLM 返回空 edges（可重跑 Step 5）|

### 4.3 高孤立率（11 篇）— 正常边界行为

综述/教材类论文知识结构较平，EU 间逻辑关系不明显，LLM 保守少建边。这是合理输出，不是 bug。孤立率最高的几篇：

| 论文 | units | 孤立率 |
|------|-------|--------|
| Bioinformatics_ Master 1 Applied Microbiology | 16 | 87.5% |
| Great Short History of Microbiology Development as a Science | 11 | 81.8% |
| Research Progress of Terahertz Technology in Microbiology | 15 | 66.7% |

---

## 5. 新增脚本说明

### 5.1 `batch_infer/batch_fill_paper_graph.py`

批量为 `output_new/`（或任意指定目录）中缺失 `_paper_graph.json` 的论文调用 LLM 构建完整图谱。

**核心逻辑：**
1. 扫描目标目录，找出有 `_hierarchy.json` 但无 `_paper_graph.json` 的论文
2. 从 `output_graphs/` 按优先级查找 citation graph（`_v2_graph_Final.json` → `_v1_graph.json` → `vlm/_citation_graph.json`）
3. 调用 `build_paper_graph.py` 的图构建逻辑 + LLM EU-引用对齐
4. 多线程并发，支持断点续跑（`--force` 覆盖）

**关键参数：**

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--output-new` | `output_new/` | 论文目录根路径 |
| `--workers` | 3 | 并发线程数 |
| `--batch-size` | 8 | 每批 LLM 对齐的引用数 |
| `--config` | `config/gpt.yaml` | API 配置文件 |
| `--force` | False | 覆盖已有 paper_graph |
| `--skip-llm` | False | 跳过 LLM（调试用，alignment_edges=0） |
| `--limit` | 0（全部） | 限制处理篇数 |
| `--dry-run` | False | 只列出任务，不执行 |

### 5.2 `batch_infer/create_filtered_output.py`

从 `output_new/` 筛选质量合格的论文，复制到新目录（默认 `output_clean/`）。

**筛选条件：** `units ≥ 4` AND `edges > 0`（兼容正常 + 高孤立率两类）

**幂等性：** 目标文件已存在时跳过（可多次运行）

---

## 6. 执行命令（按顺序）

在项目根目录 `d:\science\github\Deep-Research-Analysis-Agent` 下执行：

```powershell
# ── Step 1：创建过滤目录（156 篇合格论文）──────────────────
# 预览
python ResearchFish/batch_infer/create_filtered_output.py --dry-run

# 正式创建
python ResearchFish/batch_infer/create_filtered_output.py


# ── Step 2：批量补全 paper_graph ───────────────────────────
# 预览任务列表
python ResearchFish/batch_infer/batch_fill_paper_graph.py \
    --output-new output_clean --dry-run

# 正式执行
python ResearchFish/batch_infer/batch_fill_paper_graph.py \
    --output-new output_clean --workers 3
```

完成后，`output_clean/` 中 156 篇论文每篇都有完整的：
- `{stem}_hierarchy.json`
- `{stem}_paper_graph.json`

执行日志写入 `output_clean/fill_paper_graph.log`。

---

## 7. 待处理事项

| 优先级 | 问题 | 所需操作 |
|--------|------|---------|
| 低 | 17 篇空文件（units=0） | 修复 VLM 章节识别，重跑 Step 1→5 |
| 低 | `Review of the Microbiological Diagnostic Approaches of COVID-19`（edges=0 但 units 正常）| 单独重跑 Step 5（`build_epistemic_hierarchy`）|
| 低 | `s41586-024-08313-z`、`s41586-024-08440-7`（全 experiment 维度）| EU 多样性不足，需重跑 Step 2–4 或手工补充 |
