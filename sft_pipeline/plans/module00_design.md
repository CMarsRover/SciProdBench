# 模块0设计文档：文件转换器 (File Converter)

## 1. 模块职责

模块0是整个 sft_pipeline 的**数据入口网关**，负责将散落在两个源目录下的三类原始文件，**发现 → 校验 → 合并 → 规范化**，输出统一格式的 `AnchorBundle`，写入 `sft_pipeline/sft/{paper_id}/` 目录，供后续所有模块消费。

---

## 2. 数据流总览

```mermaid
flowchart TD
    A[output_align/{paper_id}/vlm/] -->|cognitive_nodes_aligned_llm.json| C[Module 0]
    A -->|epistemic_units_corrected.json| C
    B[output_graphs/{paper_id}/] -->|v2_graph_Final.json| C
    C -->|校验 + 合并 + 规范化| D[sft_pipeline/sft/{paper_id}/anchor_bundle.json]
    C -->|转换报告| E[sft_pipeline/sft/{paper_id}/convert_report.json]
```

---

## 3. 目录结构

```
sft_pipeline/
└── module00_file_converter/
    ├── __init__.py
    ├── converter.py          # 核心转换逻辑（FileConverter 类）
    ├── schema.py             # AnchorBundle 数据结构定义（dataclass）
    ├── validator.py          # 字段完整性 + 交叉引用一致性校验
    ├── batch_runner.py       # 批量扫描入口（CLI）
    └── tests/
        ├── test_converter.py
        └── test_validator.py

sft_pipeline/sft/
└── {paper_id}/
    ├── anchor_bundle.json    # 统一内部格式（模块0输出）
    └── convert_report.json   # 转换日志（成功/警告/跳过的字段）
```

---

## 4. 输入规范

每篇 anchor paper 对应三个文件，路径模式固定：

| 类型 | 路径模板 | 描述 |
|------|---------|------|
| 认知节点对齐文件 | `output_align/{paper_id}/vlm/{paper_id}_cognitive_nodes_aligned_llm.json` | 引用与认知节点的对齐关系 |
| 认知单元文件 | `output_align/{paper_id}/vlm/{paper_id}_epistemic_units_corrected.json` | 每个认知单元的属性 |
| 引用图谱文件 | `output_graphs/{paper_id}/{paper_id}_v2_graph_Final.json` | 文献间引用关系 |

**发现逻辑**：扫描 `output_align/` 所有子目录，取子目录名作为 `paper_id`，再按上述模板拼接另外两个文件路径。若某文件缺失，该 paper 记录为 `SKIPPED` 状态并写入报告。

---

## 5. 统一内部格式：AnchorBundle

```json
{
  "schema_version": "0.1.0",
  "paper_id": "10.1101_2020.05.04.075119",
  "created_at": "2026-03-26T05:00:00Z",
  "source_files": {
    "align_file":  "output_align/.../..._cognitive_nodes_aligned_llm.json",
    "eu_file":     "output_align/.../..._epistemic_units_corrected.json",
    "graph_file":  "output_graphs/.../_v2_graph_Final.json"
  },
  "anchor": {
    "paper_id":  "...",
    "title":     "...",
    "authors":   ["..."],
    "doi":       "..."
  },
  "eu_nodes": [
    {
      "node_id":        "EU-001",
      "labels":         ["Hypothesis"],
      "dimension":      "...",
      "text":           "...",
      "source_section": "...",
      "search_queries": ["..."],
      "status":         "active",
      "confidence":     0.9
    }
  ],
  "references": [
    {
      "ref_id":          "R001",
      "ref_num":         1,
      "raw_text":        "...",
      "doi":             "...",
      "title":           "...",
      "authors":         ["..."],
      "citation_type":   "supportive",
      "citation_context":"..."
    }
  ],
  "alignments": [
    {
      "ref_id":              "R001",
      "citation_type":       "supportive",
      "cognitive_nodes":     ["EU-001"],
      "alignment_reasoning": "...",
      "alignment_source":    "llm"
    }
  ],
  "convert_status": "OK"
}
```

---

## 6. 校验逻辑

### 6.1 字段完整性校验（FieldValidator）

| 检查项 | 规则 | 失败级别 |
|--------|------|---------|
| `paper_id` 存在 | 三个文件的 paper_id 一致 | ERROR（中止） |
| `eu_nodes` 非空 | 至少1个认知单元 | WARNING |
| `references` 非空 | 至少1个引用 | WARNING |
| `alignments` 非空 | 至少1条对齐记录 | WARNING |
| `confidence` 范围 | `[0.0, 1.0]` | WARNING（修剪到范围内） |

### 6.2 交叉引用一致性校验（CrossRefValidator）

| 检查项 | 规则 | 失败级别 |
|--------|------|---------|
| alignment.ref_id 存在于 references | 每个对齐中的 ref_id 必须在 references 列表中 | WARNING（丢弃孤立对齐） |
| alignment.cognitive_nodes 存在于 eu_nodes | 每个认知节点 ID 必须在 eu_nodes 中 | WARNING（丢弃无效节点引用） |

---

## 7. FileConverter 类接口

```python
class FileConverter:
    def __init__(self, base_dir: Path): ...
    
    def convert_single(self, paper_id: str) -> AnchorBundle:
        """转换单篇论文，返回 AnchorBundle 对象"""
    
    def save(self, bundle: AnchorBundle, out_dir: Path) -> Path:
        """将 AnchorBundle 序列化为 anchor_bundle.json，返回输出路径"""
    
    def run(self, paper_id: str, out_dir: Path) -> ConvertResult:
        """convert_single + validate + save 的组合接口"""
```

---

## 8. 批量扫描入口（CLI）

```bash
# 单篇
python -m sft_pipeline.module00_file_converter.batch_runner \
    --paper_id 10.1101_2020.05.04.075119

# 全量批量（扫描 output_align/ 所有子目录）
python -m sft_pipeline.module00_file_converter.batch_runner \
    --batch

# 指定基础目录
python -m sft_pipeline.module00_file_converter.batch_runner \
    --batch --base_dir /data/project
```

**输出格式**（终端摘要）：
```
[OK]      10.1101_2020.05.04.075119 → sft_pipeline/sft/.../anchor_bundle.json
[WARNING] paper_xyz: 3 alignments with unknown ref_id dropped
[SKIPPED] paper_abc: missing output_graphs file
────────────────────────────────────────
Total: 42 OK | 5 WARNING | 2 SKIPPED
```

---

## 9. 输出报告格式（convert_report.json）

```json
{
  "paper_id": "10.1101_2020.05.04.075119",
  "status": "OK",
  "warnings": [
    "3 alignments with unknown ref_id were dropped"
  ],
  "stats": {
    "eu_nodes_count":    24,
    "references_count":  58,
    "alignments_count":  47,
    "alignments_dropped": 3
  },
  "converted_at": "2026-03-26T05:00:00Z"
}
```

---

## 10. 与后续模块的接口约定

下游模块（模块一～五）只需读取 `sft_pipeline/sft/{paper_id}/anchor_bundle.json`，无需感知原始文件路径。接口约定：

```python
from sft_pipeline.module00_file_converter.schema import AnchorBundle

bundle = AnchorBundle.load(sft_dir / paper_id / "anchor_bundle.json")
```

---

## 11. 测试方案

| 测试用例 | 预期结果 |
|---------|---------|
| 三文件齐全、数据干净 | status=OK, 无警告 |
| 缺失 graph_file | 抛出 FileNotFoundError，status=SKIPPED |
| paper_id 不一致 | 抛出 ValidationError，status=ERROR |
| alignment 引用不存在的 ref_id | status=WARNING，孤立记录被丢弃 |
| confidence 超出 [0,1] | status=WARNING，值被修剪 |
| eu_nodes 为空列表 | status=WARNING |

---

## 12. 实现文件清单

| 文件 | 主要内容 |
|------|---------|
| [`schema.py`](sft_pipeline/module00_file_converter/schema.py) | `AnchorBundle`、`EUNode`、`Reference`、`Alignment` dataclass |
| [`validator.py`](sft_pipeline/module00_file_converter/validator.py) | `FieldValidator`、`CrossRefValidator` |
| [`converter.py`](sft_pipeline/module00_file_converter/converter.py) | `FileConverter` 主类，三文件读取 + 合并 + 调用校验 |
| [`batch_runner.py`](sft_pipeline/module00_file_converter/batch_runner.py) | CLI argparse 入口，批量扫描逻辑 |
| [`__init__.py`](sft_pipeline/module00_file_converter/__init__.py) | 导出公共 API |
