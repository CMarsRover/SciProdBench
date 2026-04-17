# Deep-Research-Analysis-Agent

构建面向科学大模型（AI for Science）的 Agent 轨迹与检索增强（RAG）数据集合成管线。

## 核心特性

- **MinerU Integration** — 深度集成 MinerU API 与视觉大模型（VLM），精准提取 PDF 文献中的 Markdown 文本、LaTeX 公式、HTML 表格及原图关联，为图谱构建提供无损的底层数据契约。
- **Epistemic Unit Extraction** — 基于 9 维认知框架（experiment / claim / mechanism / evidence / assumption / boundary / formulation / contrast / open），从论文中自动提取结构化知识单元。
- **Multi-Model Validation** — Gemini 提取 + Claude 审校的双模型协作流程，确保抽取质量。
- **Knowledge Graph Construction** — 自动构建包含层级依赖（DAG）、引用对齐和论文元数据的完整知识图谱。

## 目录结构

```
DRA/
├── PaperDownload/                # 论文批量抓取模块
│   ├── configs/                  # 下载配置 (时间范围、过滤条件等)
│   └── src/00_downloader/        # BioRxiv API 客户端与 PDF 下载器
├── MinerUParser/                 # MinerU 解析模块
│   ├── configs/                  # MinerU API 配置
│   └── src/01_parser/            # 离线解析与结构化清洗
├── ResearchFish/                 # 知识图谱构建核心管线
│   ├── config/                   # API 配置 (gemini.yaml / Claude.yaml / gpt.yaml)
│   ├── prompts/                  # System prompt 与 Skill prompt
│   │   ├── bioinformatics_sys.yaml   # 9 维度定义 (EU 提取用)
│   │   ├── hierarchy_system.yaml     # DAG 边约束 (层级构建用)
│   │   ├── Skill_claude_reviewer.md  # Claude 审校 Skill
│   │   └── Skill_gemini_fix.md       # Gemini 修正 Skill
│   ├── output/                   # 各论文处理结果 (按 DOI 组织)
│   │   └── <paper_id>/vlm/
│   │       ├── *_restored_sections.json
│   │       ├── *_epistemic_units.json
│   │       ├── *_review_claude.json
│   │       ├── *_epistemic_units_corrected.json
│   │       ├── *_hierarchy.json
│   │       ├── *_citation_graph.json
│   │       └── *_paper_graph.json     # 最终完整图谱
│   └── src/                          # 核心脚本
│       ├── restore_ocr_sections.py        # Step 1: 章节还原
│       ├── extract_epistemic_units_gemini.py  # Step 2: EU 提取
│       ├── validate_epistemic_units_claude.py # Step 3: Claude 审校
│       ├── decoupled_epistemic_review.py      # Step 4: 修正整合
│       ├── build_epistemic_hierarchy.py       # Step 5: 层级构建
│       ├── build_paper_graph.py               # Step 6: 完整图谱
│       └── batch_process_papers.py            # 批量处理编排器
└── README.md
```

## ResearchFish 管线

从 MinerU 解析结果到完整知识图谱的 6 步管线：

### Step 1: 章节还原 — `restore_ocr_sections.py`

基于 MinerU 的 OCR/VLM 解析结果，还原论文的章节结构（Abstract / Introduction / Methods / Results / Discussion 等），为后续按章节定位的 EU 提取提供基础。

```bash
python src/restore_ocr_sections.py \
  --input  output/<paper_id>/vlm/<paper_id>_content_list_v2.json \
  --output output/<paper_id>/vlm/<paper_id>_restored_sections_v2.json
```

**输入**: `*_content_list_v2.json` (MinerU 解析的内容列表)
**输出**: `*_restored_sections_v2.json` (结构化章节文本)

### Step 2: Epistemic Unit 提取 — `extract_epistemic_units_gemini.py`

调用 Gemini 模型，按 9 个认知维度从论文各章节中提取 EpistemicUnit 节点。每个节点包含 `local_id`、`dimension`、`text`、`source_section`、`trigger_phrase`、`citations` 等字段。

```bash
python src/extract_epistemic_units_gemini.py \
  --config   config/gemini.yaml \
  --sections output/<paper_id>/vlm/<paper_id>_restored_sections_v2.json \
  --output   output/<paper_id>/vlm/<paper_id>_epistemic_units.json
```

**输入**: `*_restored_sections_v2.json`
**输出**: `*_epistemic_units.json` (9 维 EU 节点列表)
**Prompt**: `prompts/bioinformatics_sys.yaml`

### Step 3: Claude 审校 — `validate_epistemic_units_claude.py`

使用 Claude 模型对 Gemini 提取的 EU 进行交叉验证，生成审校意见（包括维度分类是否正确、text 是否准确引用原文、是否存在遗漏等）。

```bash
python src/validate_epistemic_units_claude.py \
  --eu       output/<paper_id>/vlm/<paper_id>_epistemic_units.json \
  --sections output/<paper_id>/vlm/<paper_id>_restored_sections_v2.json \
  --config   config/Claude.yaml \
  --output   output/<paper_id>/vlm/<paper_id>_review_claude.json
```

**输入**: `*_epistemic_units.json` + `*_restored_sections_v2.json`
**输出**: `*_review_claude.json` (审校意见)
**Prompt**: `prompts/Skill_claude_reviewer.md`

### Step 4: 修正整合 — `decoupled_epistemic_review.py`

基于 Claude 的审校意见，调用 Gemini 自动修正 EU 节点（合并重复节点、修正维度分类、补充遗漏等），生成校正后的最终版本。

```bash
python src/decoupled_epistemic_review.py \
  --eu     output/<paper_id>/vlm/<paper_id>_epistemic_units.json \
  --review output/<paper_id>/vlm/<paper_id>_review_claude.json \
  --config config/gemini.yaml \
  --output output/<paper_id>/vlm/<paper_id>_epistemic_units_corrected.json
```

**输入**: `*_epistemic_units.json` + `*_review_claude.json`
**输出**: `*_epistemic_units_corrected.json` (校正后 EU)
**Prompt**: `prompts/Skill_gemini_fix.md`

### Step 5: 层级构建 — `build_epistemic_hierarchy.py`

基于校正后的 EU 节点，调用 LLM 分析节点间的依赖关系，构建有向无环图（DAG）。支持 17 种关系类型（produces / supports / explains / limits 等），并自动进行环检测和层级分配。

```bash
python src/build_epistemic_hierarchy.py \
  --config config/gemini.yaml \
  --input  output/<paper_id>/vlm/<paper_id>_epistemic_units_corrected.json

# 批量处理
python src/build_epistemic_hierarchy.py \
  --config config/gemini.yaml --batch --output-root output/ --skip-existing
```

**输入**: `*_epistemic_units_corrected.json`
**输出**: `*_hierarchy.json` (EU 节点 + DAG 边 + 层级分配)
**Prompt**: `prompts/hierarchy_system.yaml`

### Step 6: 完整图谱构建 — `build_paper_graph.py`

将层级关系图（hierarchy）与引用图（citation_graph）合并，并调用 LLM 做引用→EU 节点的语义对齐，输出包含所有节点和关系的完整知识图谱。

```bash
python src/build_paper_graph.py \
  --hierarchy output/<paper_id>/vlm/<paper_id>_hierarchy.json \
  --graph     output/<paper_id>/vlm/<paper_id>_citation_graph.json \
  --config    config/gemini.yaml \
  --output    output/<paper_id>/vlm/<paper_id>_paper_graph.json

# 仅合并结构，跳过 LLM 对齐
python src/build_paper_graph.py --hierarchy ... --graph ... --config ... --skip-llm
```

**输入**: `*_hierarchy.json` + `*_citation_graph.json`
**输出**: `*_paper_graph.json` (完整知识图谱)

输出图谱包含：
- **节点**: Paper / EpistemicUnit (9 维) / CitedPaper
- **关系**: HAS_* (所有权) / PRODUCES / SUPPORTS / EXPLAINS 等 (层级 DAG) / CITES / CITED_SUPPORTING / CITED_DERIVATIVE / CITED_CONTRASTING (引用对齐)

### 批量处理 — `batch_process_papers.py`

编排 Step 1-5 的批量执行（支持多 worker 并行、断点续跑、跳过已完成）：

```bash
python src/batch_process_papers.py \
  --claude_key "sk-xxx" \
  --v1_workers 30 \
  --v2_workers 15
```

## 快速开始

### 1. 环境准备

```bash
git clone https://github.com/YourUsername/DRA.git
cd DRA
pip install -r requirements.txt
```

### 2. 配置 API

在 `ResearchFish/config/` 下配置模型 API：

```yaml
# config/gemini.yaml
provider: google
model_name: gemini-3-flash-preview-thinking
api_base_url: "http://your-proxy/v1"
api_key: "your-api-key"
```

### 3. 单篇论文处理

```bash
cd ResearchFish

# Step 1-4: EU 提取与校正
python src/restore_ocr_sections.py --input output/<id>/vlm/<id>_content_list_v2.json --output output/<id>/vlm/<id>_restored_sections_v2.json
python src/extract_epistemic_units_gemini.py --config config/gemini.yaml --sections output/<id>/vlm/<id>_restored_sections_v2.json --output output/<id>/vlm/<id>_epistemic_units.json
python src/validate_epistemic_units_claude.py --eu output/<id>/vlm/<id>_epistemic_units.json --sections output/<id>/vlm/<id>_restored_sections_v2.json --config config/Claude.yaml --output output/<id>/vlm/<id>_review_claude.json
python src/decoupled_epistemic_review.py --eu output/<id>/vlm/<id>_epistemic_units.json --review output/<id>/vlm/<id>_review_claude.json --config config/gemini.yaml --output output/<id>/vlm/<id>_epistemic_units_corrected.json

# Step 5: 构建层级
python src/build_epistemic_hierarchy.py --config config/gemini.yaml --input output/<id>/vlm/<id>_epistemic_units_corrected.json

# Step 6: 构建完整图谱
python src/build_paper_graph.py --hierarchy output/<id>/vlm/<id>_hierarchy.json --graph output/<id>/vlm/<id>_citation_graph.json --config config/gemini.yaml --output output/<id>/vlm/<id>_paper_graph.json
```

## 路线图

- [x] Phase 1: 离线数据基础建设（MinerU 异步解析与 Markdown 结构化清洗）
- [x] Phase 2: Epistemic Unit 提取与多模型校验管线
- [x] Phase 3: 层级 DAG 构建与引用对齐，输出完整知识图谱
- [ ] Phase 4: 基于图谱路径的逆向科学问题生成
- [ ] Phase 5: 引入环境模拟器与错误注入，产出 Agent Trajectory 数据集
- [ ] Phase 6: 基准化测试（DeepResearch Bench / DRACO）