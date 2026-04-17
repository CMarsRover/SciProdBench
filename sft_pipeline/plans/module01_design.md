# Module 01 设计文档：图谱分析与置信度引擎 (Graph & Confidence Engine)

## 1. 模块职责

Module 01 是 SFT Pipeline 的**权重标注层**，负责读取 Module 00 输出的 `anchor_bundle.json`，通过纯算法对每个引用节点计算综合权重并打标签，同时分析认知节点间的关联强度。输出 `enriched_bundle.json`，供 Module 02 采样引擎消费。

**核心原则**：纯算法实现，不依赖大模型调用。

---

## 2. 数据流

```mermaid
flowchart TD
    A[anchor_bundle.json] --> B[ConfidenceEngine]
    B --> C1[IndegreeScorer]
    B --> C2[CooccurrenceScorer]
    B --> C3[CitationTypeScorer]
    B --> C4[EUConfidenceScorer]
    B --> C5[AuthorityScorer - 预留]
    C1 --> D[WeightAggregator]
    C2 --> D
    C3 --> D
    C4 --> D
    C5 --> D
    D --> E[Labeler]
    B --> F[EUAssociationAnalyzer]
    E --> G[enriched_bundle.json]
    F --> G
```

---

## 3. 目录结构

```
sft_pipeline/
└── module01_confidence_engine/
    ├── __init__.py
    ├── engine.py              # ConfidenceEngine 主类，串联所有流程
    ├── scorers.py             # 各维度评分器（IndegreeScorer 等）
    ├── labeler.py             # 标签分类策略
    ├── eu_analyzer.py         # 认知节点关联强度分析
    ├── config.py              # 权重配置与阈值常量
    ├── cli.py                 # CLI 入口（单篇 / 批量）
    └── tests/
        ├── test_scorers.py
        ├── test_engine.py
        └── test_labeler.py
```

---

## 4. 输入规范

直接读取 Module 00 的输出：

```
sft_pipeline/sft/{paper_id}/anchor_bundle.json
```

关键输入字段（仅列出 Module 01 依赖的部分）：

| 来源 | 字段 | 用途 |
|------|------|------|
| `eu_nodes[].confidence` | `float` | EU 置信度继承计算 |
| `eu_nodes[].indegree` | `int` | 参考校验（Module 01 会独立重算） |
| `references[].citation_type` | `str` | 引用类型加权 |
| `references[].citation_type_confidence` | `float` | 类型置信度（LLM 语义信号） |
| `references[].citation_context` | `str` | 共现分组依据 |
| `alignments[].ref_id` | `str` | 引用 → EU 映射 |
| `alignments[].cognitive_nodes` | `dict` | 按维度分组的关联节点 |

---

## 5. 权重计算算法

### 5.1 四维评分体系

每个引用节点的综合权重由 4 个可独立计算的维度评分加权合成，预留第 5 维度用于外部权威度数据。

#### 维度 A — 入度评分 IndegreeScorer

**含义**：一个引用被多少个认知节点关联，关联越多说明该引用越核心。

**计算方法**：
```
aligned_eu_count(ref) = count(非空 cognitive_nodes 条目 in alignment)
indegree_score(ref) = aligned_eu_count(ref) / max(aligned_eu_count) across all refs
```

**示例**（基于真实数据）：
- `ref_96` 关联了 claim_1, mechanism_1, evidence_1 → aligned_eu_count = 3
- `ref_1` 仅关联 assumption_2 → aligned_eu_count = 1
- 若最大值为 3，则 ref_96 得分 1.0，ref_1 得分 0.33

#### 维度 B — 共现频率评分 CooccurrenceScorer

**含义**：在同一 citation_context 中被共同引用的引用之间存在隐式关联。共现伙伴越多、伙伴本身越重要，该引用的网络嵌入度越高。

**计算方法**：
1. 按 `citation_context` 精确匹配分组（相同上下文 → 同组）
2. 构建共现图：同组引用两两建边
3. 每个引用的共现度 = 其共现伙伴数量
4. 归一化：`cooccurrence_score(ref) = cooccur_count(ref) / max(cooccur_count)`

**示例**：
- ref_1, ref_2, ref_3, ref_4 共享相同 citation_context → 各自共现度 = 3
- ref_5, ref_6 共享相同 citation_context → 各自共现度 = 1

#### 维度 C — 引用类型评分 CitationTypeScorer

**含义**：不同引用类型对 anchor paper 的重要性不同。`derivative`（方法继承）> `contrastive`（对比参照）> `supportive`（背景支撑）。

**计算方法**：
```
type_base_weight = {
    derivative:   1.0,
    contrastive:  0.7,
    supportive:   0.4
}

citation_type_score(ref) = type_base_weight[ref.citation_type] * ref.citation_type_confidence
```

**示例**：
- ref_7: derivative, confidence=0.9 → 1.0 × 0.9 = 0.90
- ref_8: contrastive, confidence=0.85 → 0.7 × 0.85 = 0.595
- ref_1: supportive, confidence=0.92 → 0.4 × 0.92 = 0.368

#### 维度 D — EU 置信度继承评分 EUConfidenceScorer

**含义**：高置信度认知节点关联的引用应获得更高权重。

**计算方法**：
```
对于引用 ref，收集其 alignment 中所有非空关联的 EU 节点：
  pairs = [(eu_node.confidence, alignment_entry.confidence) for each aligned node]

若 pairs 非空：
  eu_confidence_score(ref) = mean(eu_conf * align_conf for eu_conf, align_conf in pairs)
若 pairs 为空（无对齐引用）：
  eu_confidence_score(ref) = 0.0
```

**示例**：
- ref_96 关联 claim_1(conf=1.0, align_conf=0.88), mechanism_1(conf=1.0, align_conf=0.90), evidence_1(conf=0.4, align_conf=0.85)
  → (1.0×0.88 + 1.0×0.90 + 0.4×0.85) / 3 = (0.88 + 0.90 + 0.34) / 3 ≈ 0.707

#### 维度 E — 外部权威度评分 AuthorityScorer（预留接口）

**含义**：基于外部数据（如引用次数、期刊影响因子等）衡量文献的学术权威度。

**当前实现**：默认返回 `None`，不参与加权计算。

**预留接口**：
```python
class AuthorityScorer:
    def score(self, ref: dict, external_data: dict | None = None) -> float | None:
        if external_data is None:
            return None
        # 未来实现：基于 citation_count / h-index / impact_factor 计算
```

当 `authority_score` 为 `None` 时，其权重份额自动分配给其他维度。

### 5.2 综合权重聚合

```
active_weights = {dim: w for dim, w in config.weights.items() if score[dim] is not None}
normalize active_weights so they sum to 1.0

composite_weight(ref) = sum(active_weights[dim] * score[dim] for dim in active_weights)
```

**默认权重配置**：

| 维度 | 配置键 | 默认权重 | 说明 |
|------|--------|---------|------|
| 入度 | `w_indegree` | 0.25 | 结构核心度 |
| 共现 | `w_cooccurrence` | 0.15 | 网络嵌入度 |
| 类型 | `w_citation_type` | 0.30 | 关系重要性（最重要） |
| EU继承 | `w_eu_confidence` | 0.25 | 语义相关度 |
| 权威度 | `w_authority` | 0.05 | 外部权威度（预留） |

> 当 authority_score=None 时，实际生效的权重重新归一化为：入度 0.263, 共现 0.158, 类型 0.316, EU继承 0.263

---

## 6. 标签策略

### 6.1 分类规则

```python
def label(ref, composite_weight: float, has_alignment: bool) -> str:
    if not has_alignment:
        return "Optional_Enhance"
    if composite_weight >= CORE_THRESHOLD:
        return "Core_Must_Find"
    return "Optional_Enhance"
```

**默认阈值**：`CORE_THRESHOLD = 0.45`

### 6.2 阈值选择依据

基于真实数据分析：
- derivative 类型引用 + 多EU关联 → 得分通常在 0.6~0.9，属于核心引用
- supportive 背景引用 + 单EU关联 → 得分通常在 0.2~0.4，属于可替代引用
- 0.45 作为分界点可以将 ~20-30% 的引用标记为 Core_Must_Find（比例合理）

阈值可通过 `config.py` 调整。

---

## 7. 认知节点关联强度分析

### 7.1 分析目标

通过共享引用关系，计算 EU 节点之间的关联强度，输出 `eu_associations` 字段供 Module 02 采样时参考。

### 7.2 算法

```
对每对 EU 节点 (eu_a, eu_b)：
  shared_refs = 同时关联 eu_a 和 eu_b 的引用集合
  if shared_refs 非空：
    association_strength = sum(composite_weight(ref) for ref in shared_refs) / max_possible_weight
```

### 7.3 输出格式

```json
"eu_associations": [
  {
    "source": "claim_1",
    "source_dimension": "claim",
    "target": "mechanism_1",
    "target_dimension": "mechanism",
    "shared_ref_count": 5,
    "shared_refs": [
      {
        "ref_id": "ref_96",
        "citation_type": "derivative",
        "composite_weight": 0.72
      },
      {
        "ref_id": "ref_62",
        "citation_type": "supportive",
        "composite_weight": 0.45
      }
    ],
    "strength": 0.82,
    "cross_dimension": true,
    "dominant_citation_type": "derivative"
  }
]
```

**字段说明**：

| 字段 | 类型 | 说明 |
|------|------|------|
| `source` / `target` | `str` | EU 节点 ID |
| `source_dimension` / `target_dimension` | `str` | EU 节点维度（claim / mechanism / evidence 等） |
| `shared_ref_count` | `int` | 共享引用数量 |
| `shared_refs` | `list` | 共享引用详情，包含 ref_id、citation_type 和 composite_weight |
| `strength` | `float` | 关联强度 ∈ [0.0, 1.0] |
| `cross_dimension` | `bool` | 是否跨维度关联（source 和 target 维度不同） |
| `dominant_citation_type` | `str` | 共享引用中权重最高的引用类型 |

> `cross_dimension` 标记对 Module 02 采样特别有用：跨维度关联（如 claim ↔ mechanism）意味着更丰富的多跳推理路径。

---

## 8. 输出规范：enriched_bundle.json

### 8.1 扩展字段

在 `references` 数组中直接为每个引用扩展以下字段：

```json
{
  "ref_id": "ref_96",
  "ref_num": 96,
  // ... 保留所有原有字段 ...

  "composite_weight": 0.72,
  "label": "Core_Must_Find",
  "weight_components": {
    "indegree_score": 1.0,
    "cooccurrence_score": 0.33,
    "citation_type_score": 0.90,
    "eu_confidence_score": 0.707,
    "authority_score": null
  },
  "aligned_eu_ids": ["claim_1", "mechanism_1", "evidence_1"]
}
```

### 8.2 新增顶层字段

```json
{
  "schema_version": "0.2.0",
  // ... 保留所有原有顶层字段 ...

  "enrichment_meta": {
    "engine_version": "0.1.0",
    "enriched_at": "2026-03-26T14:00:00+08:00",
    "config": {
      "w_indegree": 0.25,
      "w_cooccurrence": 0.15,
      "w_citation_type": 0.30,
      "w_eu_confidence": 0.25,
      "w_authority": 0.05,
      "core_threshold": 0.45,
      "type_base_weights": {
        "derivative": 1.0,
        "contrastive": 0.7,
        "supportive": 0.4
      }
    },
    "stats": {
      "total_refs": 97,
      "core_must_find_count": 22,
      "optional_enhance_count": 75,
      "avg_composite_weight": 0.38,
      "eu_associations_count": 12
    }
  },
  "eu_associations": [
    {
      "source": "claim_1",
      "target": "mechanism_1",
      "shared_ref_count": 5,
      "strength": 0.82
    }
  ]
}
```

### 8.3 输出路径

```
sft_pipeline/sft/{paper_id}/enriched_bundle.json
```

---

## 9. 类接口设计

### 9.1 ConfidenceEngine（主入口）

```python
class ConfidenceEngine:
    def __init__(self, config: EngineConfig | None = None):
        """初始化引擎，加载配置"""

    def enrich(self, bundle: dict) -> dict:
        """
        接收 anchor_bundle dict，返回 enriched_bundle dict
        主流程：解析 → 评分 → 聚合 → 标签 → EU关联 → 组装输出
        """

    def enrich_file(self, input_path: Path, output_path: Path | None = None) -> Path:
        """
        文件级接口：读取 anchor_bundle.json，写出 enriched_bundle.json
        若 output_path 为 None，默认写入同目录下 enriched_bundle.json
        """
```

### 9.2 Scorer 基类与实现

```python
from abc import ABC, abstractmethod

class BaseScorer(ABC):
    @abstractmethod
    def score_all(self, refs: list[dict], alignments: list[dict],
                  eu_nodes: list[dict]) -> dict[str, float | None]:
        """返回 {ref_id: score} 映射"""

class IndegreeScorer(BaseScorer): ...
class CooccurrenceScorer(BaseScorer): ...
class CitationTypeScorer(BaseScorer): ...
class EUConfidenceScorer(BaseScorer): ...
class AuthorityScorer(BaseScorer): ...
```

### 9.3 Labeler

```python
class Labeler:
    def __init__(self, core_threshold: float = 0.45):
        ...

    def label(self, ref_id: str, composite_weight: float,
              has_alignment: bool) -> str:
        """返回 Core_Must_Find 或 Optional_Enhance"""
```

### 9.4 EUAssociationAnalyzer

```python
class EUAssociationAnalyzer:
    def analyze(self, alignments: list[dict],
                eu_nodes: list[dict],
                ref_weights: dict[str, float],
                ref_types: dict[str, str]) -> list[dict]:
        """
        返回 eu_associations 列表，包含共享引用详情和跨维度标记。

        参数:
          alignments: alignment 列表
          eu_nodes: EU 节点列表（用于获取维度信息）
          ref_weights: {ref_id: composite_weight} 映射
          ref_types: {ref_id: citation_type} 映射
        """
```

### 9.5 EngineConfig

```python
@dataclass
class EngineConfig:
    w_indegree: float = 0.25
    w_cooccurrence: float = 0.15
    w_citation_type: float = 0.30
    w_eu_confidence: float = 0.25
    w_authority: float = 0.05
    core_threshold: float = 0.45
    type_base_weights: dict[str, float] = field(default_factory=lambda: {
        "derivative": 1.0,
        "contrastive": 0.7,
        "supportive": 0.4
    })
```

---

## 10. CLI 入口

```bash
# 单篇处理
python -m sft_pipeline.module01_confidence_engine.cli \
    --paper_id 10.1101_2020.05.04.075119

# 批量处理（扫描 sft_pipeline/sft/ 下所有 anchor_bundle.json）
python -m sft_pipeline.module01_confidence_engine.cli \
    --batch

# 自定义配置
python -m sft_pipeline.module01_confidence_engine.cli \
    --paper_id 10.1101_2020.05.04.075119 \
    --core_threshold 0.5 \
    --w_citation_type 0.4
```

**终端输出格式**：
```
[OK] 10.1101_2020.05.04.075119 → enriched_bundle.json
     Core_Must_Find: 22 | Optional_Enhance: 75 | EU Associations: 12
────────────────────────────────────────
Total: 1 paper enriched
```

---

## 11. 测试策略

### 11.1 单元测试

| 测试文件 | 覆盖范围 |
|---------|---------|
| `test_scorers.py` | 每个 Scorer 的边界条件：空输入、单引用、全同类型 |
| `test_engine.py` | 端到端：输入 anchor_bundle → 验证 enriched_bundle 字段完整性 |
| `test_labeler.py` | 阈值边界：刚好在阈值上/下的分类正确性 |

### 11.2 关键断言

- 所有 `composite_weight` ∈ [0.0, 1.0]
- 无对齐引用的 `label` 必须为 `Optional_Enhance`
- `Core_Must_Find` 数量 < 总引用数的 50%
- `eu_associations` 中不出现自环
- enriched_bundle 保留原有 anchor_bundle 的全部字段

### 11.3 真实数据回归测试

使用 `sft_pipeline/sft/10.1101_2020.05.04.075119/anchor_bundle.json` 作为测试输入，验证输出合理性：
- ref_96（derivative + 3 EU 关联）应为 `Core_Must_Find`
- ref_10~ref_15（supportive + 无 EU 关联）应为 `Optional_Enhance`

---

## 12. 模块间接口约定

### 12.1 对上游（Module 00）的依赖

仅依赖 `anchor_bundle.json` 的结构化字段，不读取原始文件。

### 12.2 对下游（Module 02）的承诺

| 字段 | 保证 |
|------|------|
| `references[].composite_weight` | float ∈ [0.0, 1.0]，始终存在 |
| `references[].label` | `Core_Must_Find` 或 `Optional_Enhance`，始终存在 |
| `references[].aligned_eu_ids` | list[str]，可能为空 |
| `eu_associations` | list[dict]，可能为空 |
| 原有字段 | 全部原样保留，不修改 |

---

## 13. 可扩展性设计

### 13.1 新增评分维度

实现 `BaseScorer` 接口 → 注册到 `EngineConfig` → 自动参与加权聚合。无需修改核心逻辑。

### 13.2 外部权威度数据接入

`AuthorityScorer` 预留 `external_data` 参数。未来接入方式：
```python
# 方式1：传入 JSON 文件（ref_id → citation_count 映射）
engine.enrich(bundle, authority_data="citation_counts.json")

# 方式2：传入 dict
engine.enrich(bundle, authority_data={"ref_1": 1200, "ref_2": 340})
```

### 13.3 标签策略可替换

`Labeler` 可替换为更复杂的策略（如基于分布的自适应阈值、多级标签等），只需实现相同接口。
