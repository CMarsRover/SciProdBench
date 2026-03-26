# Module 00 – File Converter（文件转换器）

> 将 `output_align/` 和 `output_graphs/` 下的三类源文件合并、校验、规范化为统一的 **AnchorBundle** JSON，供 sft_pipeline 全部下游模块消费。

---

## 📁 目录结构

```
sft_pipeline/module00_file_converter/
├── __init__.py          # 包入口，导出 AnchorBundle / FileConverter
├── schema.py            # 数据结构定义（dataclass）
├── validator.py         # 两级校验：字段完整性 + 交叉引用一致性
├── converter.py         # FileConverter 主类：发现 → 合并 → 校验 → 输出
└── batch_runner.py      # CLI 入口（单篇 / 批量）
```

---

## 🔄 数据流

```
output_align/{paper_id}/vlm/
  ├── {paper_id}_cognitive_nodes_aligned_llm.json   ─┐
  └── {paper_id}_epistemic_units_corrected.json      ├──▶  Module 00  ──▶  sft_pipeline/sft/{paper_id}/
output_graphs/{paper_id}/                            │        │              ├── anchor_bundle.json
  └── {paper_id}_v2_graph_Final.json                ─┘        │              └── convert_report.json
                                                          校验 + 合并
```

### 三个输入文件

| 文件 | 来源目录 | 内容 |
|------|---------|------|
| `*_cognitive_nodes_aligned_llm.json` | `output_align/{id}/vlm/` | 引用与认知节点的对齐关系 |
| `*_epistemic_units_corrected.json` | `output_align/{id}/vlm/` | 每个认知单元的属性（标签、置信度等） |
| `*_v2_graph_Final.json` | `output_graphs/{id}/` | 文献间引用关系及元信息 |

### 输出格式

`anchor_bundle.json` 包含以下顶层字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `schema_version` | `str` | 格式版本号（当前 `0.1.0`） |
| `paper_id` | `str` | 论文标识符 |
| `anchor` | `AnchorMeta` | 锚点论文元信息（标题、作者、DOI、摘要） |
| `eu_nodes` | `List[EUNode]` | 认知单元列表 |
| `references` | `List[Reference]` | 引用文献列表 |
| `alignments` | `List[Alignment]` | 引用↔认知节点对齐记录 |
| `convert_status` | `str` | `OK` / `WARNING` / `SKIPPED` / `ERROR` |

---

## 🚀 使用方法

### CLI 命令

```bash
# 单篇转换
python -m sft_pipeline.module00_file_converter.batch_runner \
    --paper_id 10.1101_2020.05.04.075119

# 批量转换（扫描 output_align/ 所有子目录）
python -m sft_pipeline.module00_file_converter.batch_runner --batch

# 自定义目录
python -m sft_pipeline.module00_file_converter.batch_runner \
    --batch --base_dir /data/project --out_dir sft_pipeline/sft

# 详细日志
python -m sft_pipeline.module00_file_converter.batch_runner --batch -v
```

### 终端输出示例

```
14:04:08 [INFO] Found 120 paper(s) to convert
  [OK]        10.1101_2020.05.04.075119
  [WARNING]   paper_xyz  (3 alignment(s) with unknown ref_id were dropped)
  [SKIPPED]   paper_abc  !! Missing source file(s) for 'paper_abc': graph_file: ...
────────────────────────────────────────────────────────
Total: 115 OK | 3 WARNING | 2 SKIPPED  (of 120)
```

### Python API

```python
from pathlib import Path
from sft_pipeline.module00_file_converter.converter import FileConverter
from sft_pipeline.module00_file_converter.schema import AnchorBundle

# 转换单篇
converter = FileConverter(base_dir=Path("."))
bundle, report = converter.convert_single("10.1101_2020.05.04.075119")
print(f"EU nodes: {len(bundle.eu_nodes)}")
print(f"References: {len(bundle.references)}")
print(f"Status: {report.status}")

# 保存到磁盘
converter.save(bundle, report, Path("sft_pipeline/sft"))

# 从磁盘加载（下游模块使用）
bundle = AnchorBundle.load("sft_pipeline/sft/10.1101_2020.05.04.075119/anchor_bundle.json")
```

---

## ✅ 校验规则

### 第一级：字段完整性（FieldValidator）

| 检查项 | 规则 | 失败级别 |
|--------|------|---------|
| `paper_id` 非空 | align / eu 两文件的 paper_id 必须一致 | **ERROR**（中止转换） |
| `eu_nodes` 非空 | 至少 1 个认知单元 | WARNING |
| `references` 非空 | 至少 1 个引用 | WARNING |
| `alignments` 非空 | 至少 1 条对齐记录 | WARNING |
| `confidence` 范围 | 自动修剪到 `[0.0, 1.0]` | WARNING |

### 第二级：交叉引用一致性（CrossRefValidator）

| 检查项 | 规则 | 失败级别 |
|--------|------|---------|
| `alignment.ref_id` 存在性 | 必须在 references 列表中 | WARNING（孤立对齐被丢弃） |
| `alignment.cognitive_nodes[].local_id` 存在性 | 必须在 eu_nodes 中 | WARNING（无效节点引用被丢弃） |

---

## 📊 转换报告

每篇论文生成 `convert_report.json`：

```json
{
  "paper_id": "10.1101_2020.05.04.075119",
  "status": "OK",
  "warnings": [],
  "errors": [],
  "stats": {
    "eu_nodes_count": 8,
    "references_count": 97,
    "alignments_count": 97
  },
  "converted_at": "2026-03-26T06:04:08.374581+00:00"
}
```

---

## 🔌 下游模块接入

所有下游模块只需依赖 `AnchorBundle.load()`，无需感知原始文件路径：

```python
from sft_pipeline.module00_file_converter.schema import AnchorBundle

bundle = AnchorBundle.load(sft_dir / paper_id / "anchor_bundle.json")

# 访问认知单元
for eu in bundle.eu_nodes:
    print(eu.node_id, eu.dimension, eu.confidence)

# 访问引用
for ref in bundle.references:
    print(ref.ref_id, ref.title, ref.citation_type)

# 访问对齐关系
for align in bundle.alignments:
    print(align.ref_id, align.all_node_ids())
```

---

## 📋 依赖

- Python ≥ 3.10（使用 `dataclass`、`from __future__ import annotations`）
- 无第三方依赖，全部使用标准库（`json`, `pathlib`, `dataclasses`, `argparse`, `logging`）
