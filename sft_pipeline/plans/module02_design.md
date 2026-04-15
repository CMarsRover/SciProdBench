# Module 02 设计文档：动态采样引擎 (Sampling Engine)

## 1. 模块职责

Module 02 是 SFT Pipeline 的**种子生成层**，负责从 Module 01 输出的 `enriched_bundle.json` 中，按多种策略采样出认知子图（EU 节点子集 + 关联引用），每个子图作为一条 SFT 数据的种子。

**核心原则**：
- 纯算法实现，不依赖大模型
- 每种策略独立产出种子，最后去重合并
- 最终数量由图谱复杂度自动决定，不设固定上限
- 主动设计"知识边界探测"策略，为后续模块产出搜索失败样本提供种子

---

## 2. 数据流

```mermaid
flowchart TD
    A[enriched_bundle.json] --> B[SamplingEngine]
    B --> S1[FullCoverageSampler]
    B --> S2[CoreNodeSampler]
    B --> S3[ArgumentChainSampler]
    B --> S4[CrossDimensionSampler]
    B --> S5[SingleDimensionSampler]
    B --> S6[KnowledgeBoundarySampler]
    S1 --> D[SeedDeduplicator]
    S2 --> D
    S3 --> D
    S4 --> D
    S5 --> D
    S6 --> D
    D --> E[sample_plan.json]
```

---

## 3. 目录结构

```
sft_pipeline/
└── module02_sampling_engine/
    ├── __init__.py
    ├── engine.py              # SamplingEngine 主类，串联所有采样器
    ├── samplers.py            # 各策略采样器实现
    ├── dedup.py               # 种子去重与合并逻辑
    ├── config.py              # 采样配置与阈值常量
    ├── cli.py                 # CLI 入口（单篇 / 批量）
    ├── __main__.py            # python -m 入口
    └── tests/
        ├── __init__.py
        ├── test_samplers.py   # 各采样器单元测试
        └── test_engine.py     # 端到端集成测试
```

---

## 4. 输入规范

直接读取 Module 01 的输出：

```
sft_pipeline/sft/{paper_id}/enriched_bundle.json
```

关键输入字段（仅列出 Module 02 依赖的部分）：

| 来源 | 字段 | 用途 |
|------|------|------|
| `eu_nodes[].node_id` | `str` | EU 节点标识 |
| `eu_nodes[].dimension` | `str` | 维度分类（assumption/claim/mechanism/evidence/boundary/contrast/open） |
| `eu_nodes[].text` | `str` | 节点文本（传递到种子中） |
| `eu_nodes[].source_section` | `str` | 来源段落 |
| `eu_nodes[].confidence` | `float` | 置信度（用于知识边界探测） |
| `eu_nodes[].status` | `str` | resolved/partial（用于知识边界探测） |
| `eu_nodes[].indegree` | `int` | 关联引用数（用于核心节点判定） |
| `references[].ref_id` | `str` | 引用标识 |
| `references[].composite_weight` | `float` | 综合权重 |
| `references[].label` | `str` | Core_Must_Find / Optional_Enhance |
| `references[].aligned_eu_ids` | `list[str]` | 关联的 EU 节点 ID 列表 |
| `references[].citation_type` | `str` | supportive/contrastive/derivative |
| `references[].doi` | `str?` | DOI（用于知识边界探测，null 表示缺失） |
| `references[].title` | `str` | 文献标题（传递到种子中） |
| `eu_associations[]` | `list[dict]` | EU 节点间关联（用于跨维度采样和论证链采样） |
| `enrichment_meta.stats` | `dict` | 统计摘要（用于自适应参数调整） |

---

## 5. 采样策略体系

### 5.1 策略总览

| 策略 ID | 策略名称 | 粒度 | 种子内容 | 预期用途 |
|---------|---------|------|---------|---------|
| `full_coverage` | 全图覆盖 | 粗 | 所有 EU 节点 + 全量 Core 引用 | 综述级深度分析 |
| `core_node` | 核心节点优先 | 中 | 高 indegree EU + Core 引用 | 核心论点深度推理 |
| `argument_chain` | 论证链采样 | 中 | 沿认知维度链路的 EU 子集 + 链上引用 | 多跳逻辑链推理 |
| `cross_dimension` | 跨维度组合 | 中 | 基于 eu_associations 的跨维度节点簇 + 共享引用 | 跨领域关联推理 |
| `single_dimension` | 单维度深入 | 细 | 单一维度全部 EU + 关联引用 | 维度聚焦分析 |
| `knowledge_boundary` | 知识边界探测 | 细 | open/partial 节点 + 低权重/缺 DOI 引用 | 教会模型识别知识边界 |

### 5.2 策略 A — 全图覆盖 FullCoverageSampler

**目标**：生成一个包含论文完整认知结构的种子，用于综述级深度分析。

**算法**：
```
1. 选取所有 EU 节点
2. 选取所有 label=Core_Must_Find 的引用
3. 选取 label=Optional_Enhance 但 composite_weight >= optional_include_threshold 的引用
4. 产出 1 个种子
```

**配置参数**：
- `optional_include_threshold`: `float = 0.35`（Optional 引用纳入阈值）

**产出数量**：固定 1 个种子。

### 5.3 策略 B — 核心节点优先 CoreNodeSampler

**目标**：围绕高 indegree 的核心 EU 节点生成种子，每个核心节点产出一个以它为中心的子图。

**算法**：
```
1. 筛选 indegree >= core_indegree_threshold 的 EU 节点作为"锚点"
2. 对每个锚点 EU：
   a. 收集所有 aligned_eu_ids 包含该锚点的 Core_Must_Find 引用
   b. 通过 eu_associations 找到与该锚点关联强度 >= association_strength_threshold 的邻居 EU
   c. 收集邻居 EU 的 Core 引用
   d. 组装种子：锚点 EU + 邻居 EU + 收集到的引用
3. 若锚点数量为 0，降级为选取 indegree 最高的 top-2 EU 节点
```

**配置参数**：
- `core_indegree_threshold`: `int = 10`（核心 EU 的 indegree 门槛）
- `association_strength_threshold`: `float = 0.5`（邻居关联强度门槛）

**产出数量**：等于核心 EU 节点数量（通常 2~5 个）。

### 5.4 策略 C — 论证链采样 ArgumentChainSampler

**目标**：沿认知维度的逻辑链路采样，生成适合多跳推理的种子。

**认知维度链路定义**：
```
ARGUMENT_CHAINS = [
    [assumption, claim, mechanism, evidence],       # 完整论证链
    [assumption, claim, boundary],                  # 假设-论点-边界
    [mechanism, evidence, contrast],                # 机制-证据-对比
    [claim, evidence, open],                        # 论点-证据-开放问题
]
```

**算法**：
```
1. 对每条预定义链路模板：
   a. 检查 enriched_bundle 中是否存在该链路上每个维度的 EU 节点
   b. 若链路上所有维度都有至少 1 个 EU 节点：
      - 从每个维度中选取 confidence 最高的 EU 节点
      - 收集链路上所有 EU 节点的关联引用（优先 Core）
      - 验证链路上相邻维度的 EU 之间是否存在 eu_association
      - 组装种子，标记 chain_path 信息
   c. 若链路不完整（缺少某维度），跳过该链路
2. 额外：基于 eu_associations 发现数据驱动的链路
   a. 从 eu_associations 中提取所有 cross_dimension=true 的边
   b. 用 DFS/BFS 搜索长度 >= 3 的跨维度路径
   c. 对每条发现的路径，组装种子
```

**配置参数**：
- `min_chain_length`: `int = 3`（最短链路长度）
- `max_chain_length`: `int = 5`（最长链路长度）

**产出数量**：取决于图谱中存在的有效链路数（通常 2~6 个）。

### 5.5 策略 D — 跨维度组合 CrossDimensionSampler

**目标**：利用 `eu_associations` 中的跨维度关联，生成强调不同认知维度交叉的种子。

**算法**：
```
1. 从 eu_associations 中筛选 cross_dimension=true 的关联
2. 按 strength 降序排列
3. 对每条跨维度关联：
   a. 取 source EU 和 target EU 作为种子核心
   b. 收集 shared_refs 中的引用
   c. 扩展：通过 aligned_eu_ids 找到与这些引用关联的其他 EU（限制最多扩展 2 个）
   d. 组装种子
4. 合并高度重叠的种子（Jaccard EU 重叠 >= merge_threshold）
```

**配置参数**：
- `min_strength`: `float = 0.5`（最低关联强度）
- `merge_threshold`: `float = 0.7`（种子合并的 Jaccard 阈值）
- `max_expansion`: `int = 2`（最大扩展 EU 数量）

**产出数量**：取决于跨维度关联数量（通常 3~8 个，合并后 2~5 个）。

### 5.6 策略 E — 单维度深入 SingleDimensionSampler

**目标**：对每个有足够 EU 节点的维度，生成聚焦该维度的种子。

**算法**：
```
1. 按 dimension 分组所有 EU 节点
2. 对每个维度：
   a. 若该维度的 EU 节点数 >= min_nodes_per_dimension：
      - 选取该维度所有 EU 节点
      - 收集这些 EU 的全部关联引用
      - 组装种子，标记 focus_dimension
   b. 否则跳过
```

**配置参数**：
- `min_nodes_per_dimension`: `int = 1`（维度最少 EU 数量，设为 1 表示只要有就采样）

**产出数量**：等于有效维度数量（通常 3~7 个）。

### 5.7 策略 F — 知识边界探测 KnowledgeBoundarySampler

**目标**：主动选择包含不确定性信号的子图作为种子，让后续 Module 03-05 在搜索和判定时自然遇到搜索失败，最终 Module 06 合成出诚实不确定性的 SFT 数据。

**不确定性信号来源**：

| 信号 | 来源字段 | 判定条件 |
|------|---------|---------|
| 开放问题 EU | `eu_nodes[].dimension` | `== "open"` |
| 部分解决 EU | `eu_nodes[].status` | `== "partial"` |
| 低置信度 EU | `eu_nodes[].confidence` | `< low_confidence_threshold` |
| 缺 DOI 引用 | `references[].doi` | `== null` |
| 低权重引用 | `references[].composite_weight` | `< low_weight_threshold` |

**算法**：
```
1. 收集所有不确定性 EU 节点：
   uncertain_eus = [eu for eu in eu_nodes if
       eu.dimension == "open" or
       eu.status == "partial" or
       eu.confidence < low_confidence_threshold]

2. 收集所有不确定性引用：
   uncertain_refs = [ref for ref in references if
       ref.doi is None or
       ref.composite_weight < low_weight_threshold]

3. 构建种子：
   a. 对每个不确定性 EU：
      - 收集其关联引用（优先选择不确定性引用）
      - 通过 eu_associations 找到与之关联的"确定性" EU（作为对比锚点）
      - 组装种子：不确定性 EU + 对比锚点 EU + 混合引用
   b. 对孤立的不确定性引用（未被任何不确定性 EU 关联）：
      - 找到其 aligned_eu_ids 中的 EU
      - 组装种子

4. 为每个种子标记 boundary_signals 列表，记录触发的不确定性信号类型
```

**配置参数**：
- `low_confidence_threshold`: `float = 0.4`（低置信度 EU 门槛）
- `low_weight_threshold`: `float = 0.3`（低权重引用门槛）

**产出数量**：取决于不确定性信号数量（通常 1~4 个）。

---

## 6. 种子去重与合并

### 6.1 去重策略

由于多种策略可能产出高度重叠的种子，需要去重合并。

**算法**：
```
1. 对所有种子按 EU 节点集合计算 Jaccard 相似度
2. 构建相似度图：Jaccard >= dedup_threshold 的种子对建边
3. 对每个连通分量：
   a. 选择包含 EU 节点最多的种子作为"主种子"
   b. 将其他种子的独有引用合并到主种子
   c. 合并 strategy_tags（保留所有来源策略标记）
   d. 合并 boundary_signals（若有）
4. 输出去重后的种子列表
```

**配置参数**：
- `dedup_threshold`: `float = 0.8`（Jaccard 去重阈值）

### 6.2 种子质量校验

去重后对每个种子执行质量校验：

```
1. eu_count >= 1（至少包含 1 个 EU 节点）
2. ref_count >= 1（至少包含 1 个引用）
3. 若 strategy 不是 knowledge_boundary：
   - core_ref_ratio >= 0.3（Core 引用占比不低于 30%）
4. 不存在完全相同的种子（EU 集合 + 引用集合完全一致）
```

不通过校验的种子标记 `quality_flag: "warning"` 但不丢弃（留给下游判断）。

---

## 7. 输出规范：sample_plan.json

### 7.1 顶层结构

```json
{
  "schema_version": "0.3.0",
  "paper_id": "10.1101_2020.05.04.075119",
  "source_file": "enriched_bundle.json",
  "sampled_at": "2026-03-26T16:00:00+08:00",
  "sampling_meta": {
    "engine_version": "0.1.0",
    "config": { ... },
    "stats": {
      "total_seeds": 12,
      "seeds_by_strategy": {
        "full_coverage": 1,
        "core_node": 3,
        "argument_chain": 2,
        "cross_dimension": 2,
        "single_dimension": 3,
        "knowledge_boundary": 1
      },
      "pre_dedup_count": 18,
      "dedup_merged_count": 6,
      "avg_eu_per_seed": 3.5,
      "avg_ref_per_seed": 8.2
    }
  },
  "seeds": [ ... ]
}
```

### 7.2 单个种子结构

```json
{
  "seed_id": "seed_001",
  "strategy_tags": ["core_node", "cross_dimension"],
  "granularity": "medium",
  "quality_flag": "ok",

  "eu_nodes": [
    {
      "node_id": "claim_1",
      "dimension": "claim",
      "text": "We demonstrate that combining...",
      "source_section": "ABSTRACT",
      "confidence": 1.0,
      "indegree": 21,
      "role_in_seed": "anchor"
    },
    {
      "node_id": "mechanism_1",
      "dimension": "mechanism",
      "text": "The mechanism involves...",
      "source_section": "DISCUSSION",
      "confidence": 1.0,
      "indegree": 18,
      "role_in_seed": "neighbor"
    }
  ],

  "references": [
    {
      "ref_id": "ref_96",
      "title": "...",
      "doi": "10.xxxx/...",
      "citation_type": "derivative",
      "composite_weight": 0.7333,
      "label": "Core_Must_Find",
      "aligned_eu_ids_in_seed": ["claim_1", "mechanism_1"]
    }
  ],

  "chain_path": ["claim", "mechanism"],
  "focus_dimension": null,
  "boundary_signals": [],

  "seed_stats": {
    "eu_count": 2,
    "ref_count": 5,
    "core_ref_count": 3,
    "optional_ref_count": 2,
    "dimension_coverage": ["claim", "mechanism"],
    "cross_dimension_pairs": 1
  }
}
```

### 7.3 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `seed_id` | `str` | 种子唯一标识，格式 `seed_NNN` |
| `strategy_tags` | `list[str]` | 产出该种子的策略列表（去重合并后可能有多个） |
| `granularity` | `str` | coarse / medium / fine，由 EU 节点数自动判定 |
| `quality_flag` | `str` | ok / warning |
| `eu_nodes` | `list[dict]` | 种子中的 EU 节点子集（含 role_in_seed 标记） |
| `eu_nodes[].role_in_seed` | `str` | anchor / neighbor / chain_node / boundary_probe |
| `references` | `list[dict]` | 种子中的引用子集 |
| `references[].aligned_eu_ids_in_seed` | `list[str]` | 该引用在本种子中关联的 EU 节点（非全局） |
| `chain_path` | `list[str]?` | 论证链路径（仅 argument_chain 策略产出） |
| `focus_dimension` | `str?` | 聚焦维度（仅 single_dimension 策略产出） |
| `boundary_signals` | `list[str]` | 不确定性信号列表（仅 knowledge_boundary 策略产出） |
| `seed_stats` | `dict` | 种子统计摘要 |

### 7.4 粒度自动判定规则

```python
def determine_granularity(eu_count: int) -> str:
    if eu_count >= 5:
        return "coarse"
    elif eu_count >= 3:
        return "medium"
    else:
        return "fine"
```

### 7.5 输出路径

```
sft_pipeline/sft/{paper_id}/sample_plan.json
```

---

## 8. 类接口设计

### 8.1 SamplingEngine（主入口）

```python
class SamplingEngine:
    def __init__(self, config: SamplingConfig | None = None):
        """初始化引擎，加载配置，注册所有采样器"""

    def sample(self, enriched_bundle: dict) -> dict:
        """
        接收 enriched_bundle dict，返回 sample_plan dict
        主流程：解析 → 各策略采样 → 去重合并 → 质量校验 → 组装输出
        """

    def sample_file(self, input_path: Path, output_path: Path | None = None) -> Path:
        """
        文件级接口：读取 enriched_bundle.json，写出 sample_plan.json
        若 output_path 为 None，默认写入同目录下 sample_plan.json
        """
```

### 8.2 BaseSampler 基类与实现

```python
from abc import ABC, abstractmethod

class BaseSampler(ABC):
    """采样器基类"""

    @property
    @abstractmethod
    def strategy_id(self) -> str:
        """策略标识符"""

    @abstractmethod
    def sample(self, eu_nodes: list[dict], references: list[dict],
               eu_associations: list[dict], config: SamplingConfig) -> list[dict]:
        """
        返回种子列表，每个种子为 dict 包含 eu_node_ids, ref_ids 等
        """

class FullCoverageSampler(BaseSampler): ...
class CoreNodeSampler(BaseSampler): ...
class ArgumentChainSampler(BaseSampler): ...
class CrossDimensionSampler(BaseSampler): ...
class SingleDimensionSampler(BaseSampler): ...
class KnowledgeBoundarySampler(BaseSampler): ...
```

### 8.3 SeedDeduplicator

```python
class SeedDeduplicator:
    def __init__(self, threshold: float = 0.8):
        """初始化去重器"""

    def deduplicate(self, seeds: list[dict]) -> list[dict]:
        """
        对种子列表执行去重合并
        返回去重后的种子列表
        """

    @staticmethod
    def jaccard_similarity(set_a: set, set_b: set) -> float:
        """计算两个集合的 Jaccard 相似度"""
```

### 8.4 SamplingConfig

```python
@dataclass
class SamplingConfig:
    # 全图覆盖
    optional_include_threshold: float = 0.35

    # 核心节点优先
    core_indegree_threshold: int = 10
    association_strength_threshold: float = 0.5

    # 论证链
    min_chain_length: int = 3
    max_chain_length: int = 5
    argument_chains: list[list[str]] = field(default_factory=lambda: [
        ["assumption", "claim", "mechanism", "evidence"],
        ["assumption", "claim", "boundary"],
        ["mechanism", "evidence", "contrast"],
        ["claim", "evidence", "open"],
    ])

    # 跨维度组合
    cross_dim_min_strength: float = 0.5
    cross_dim_merge_threshold: float = 0.7
    cross_dim_max_expansion: int = 2

    # 单维度深入
    min_nodes_per_dimension: int = 1

    # 知识边界探测
    low_confidence_threshold: float = 0.4
    low_weight_threshold: float = 0.3

    # 去重
    dedup_threshold: float = 0.8
```

---

## 9. 真实数据推演

基于 `enriched_bundle.json`（paper_id: 10.1101_2020.05.04.075119）的真实数据：

**输入概况**：
- 8 个 EU 节点：assumption_1, assumption_2, claim_1, mechanism_1, evidence_1, boundary_1, contrast_1, open_1
- 97 个引用：44 Core_Must_Find + 53 Optional_Enhance
- 8 条 eu_associations（全部 cross_dimension=true）

**各策略预期产出**：

| 策略 | 预期种子数 | 说明 |
|------|-----------|------|
| full_coverage | 1 | 全部 8 EU + ~50 引用 |
| core_node | 3 | claim_1(indegree=21), mechanism_1(18), assumption_1(12) 各一个 |
| argument_chain | 2~3 | assumption→claim→mechanism→evidence 链完整；claim→evidence→open 链完整 |
| cross_dimension | 3~4 | claim↔mechanism(strength=0.76), claim↔evidence(1.0), boundary↔claim(0.83) 等 |
| single_dimension | 7 | 7 个有效维度各一个（assumption×2, claim×1, mechanism×1, evidence×1, boundary×1, contrast×1, open×1） |
| knowledge_boundary | 1~2 | open_1(partial, conf=0.2) + contrast_1(conf=0.5) + 缺 DOI 引用 |

**去重前**：约 17~20 个种子
**去重后**：预计 10~14 个种子（core_node 和 cross_dimension 会有较多重叠）

---

## 10. CLI 入口

```bash
# 单篇处理
python -m sft_pipeline.module02_sampling_engine \
    --paper_id 10.1101_2020.05.04.075119

# 批量处理
python -m sft_pipeline.module02_sampling_engine \
    --batch

# 自定义配置
python -m sft_pipeline.module02_sampling_engine \
    --paper_id 10.1101_2020.05.04.075119 \
    --core_indegree_threshold 15 \
    --dedup_threshold 0.7

# 指定策略子集
python -m sft_pipeline.module02_sampling_engine \
    --paper_id 10.1101_2020.05.04.075119 \
    --strategies core_node,argument_chain,knowledge_boundary
```

**终端输出格式**：
```
[OK] 10.1101_2020.05.04.075119 → sample_plan.json
     Seeds: 12 (pre-dedup: 18)
     By strategy: full_coverage=1 core_node=3 argument_chain=2
                  cross_dimension=2 single_dimension=3 knowledge_boundary=1
     Granularity: coarse=1 medium=5 fine=6
────────────────────────────────────────
Total: 1 paper sampled
```

---

## 11. 测试策略

### 11.1 单元测试

| 测试文件 | 覆盖范围 |
|---------|---------|
| `test_samplers.py` | 每个采样器的边界条件：空输入、单 EU、无 association、全 partial EU |
| `test_engine.py` | 端到端：输入 enriched_bundle → 验证 sample_plan 字段完整性 |

### 11.2 关键断言

- 每个种子至少包含 1 个 EU 和 1 个引用
- `seed_id` 全局唯一
- `strategy_tags` 非空
- `granularity` 与 `eu_count` 一致
- 去重后不存在 Jaccard >= dedup_threshold 的种子对
- `knowledge_boundary` 种子的 `boundary_signals` 非空
- `argument_chain` 种子的 `chain_path` 长度 >= min_chain_length
- sample_plan 保留 paper_id 和 source_file 信息

### 11.3 真实数据回归测试

使用 `sft_pipeline/sft/10.1101_2020.05.04.075119/enriched_bundle.json` 作为测试输入：
- 验证产出种子数量在合理范围（8~20）
- 验证 full_coverage 种子包含所有 8 个 EU 节点
- 验证 knowledge_boundary 种子包含 open_1 节点
- 验证 argument_chain 种子的 chain_path 维度顺序合理

---

## 12. 模块间接口约定

### 12.1 对上游（Module 01）的依赖

仅依赖 `enriched_bundle.json` 的结构化字段，不读取原始文件或 anchor_bundle.json。

Module 01 承诺的字段（Module 02 直接消费）：

| 字段 | 保证 |
|------|------|
| `references[].composite_weight` | float ∈ [0.0, 1.0]，始终存在 |
| `references[].label` | Core_Must_Find 或 Optional_Enhance，始终存在 |
| `references[].aligned_eu_ids` | list[str]，可能为空 |
| `eu_associations` | list[dict]，可能为空 |
| 原有字段 | 全部原样保留 |

### 12.2 对下游（Module 03）的承诺

| 字段 | 保证 |
|------|------|
| `seeds[].seed_id` | str，全局唯一 |
| `seeds[].eu_nodes` | list[dict]，至少 1 个元素 |
| `seeds[].references` | list[dict]，至少 1 个元素 |
| `seeds[].strategy_tags` | list[str]，非空 |
| `seeds[].granularity` | coarse / medium / fine |
| `seeds[].boundary_signals` | list[str]，可能为空 |
| `seeds[].chain_path` | list[str] 或 null |
| `seeds[].seed_stats` | dict，始终存在 |

---

## 13. 可扩展性设计

### 13.1 新增采样策略

实现 `BaseSampler` 接口 → 在 `SamplingEngine.__init__` 中注册 → 自动参与采样和去重。无需修改核心逻辑。

```python
class CustomSampler(BaseSampler):
    @property
    def strategy_id(self) -> str:
        return "custom_strategy"

    def sample(self, eu_nodes, references, eu_associations, config):
        # 自定义采样逻辑
        ...
```

### 13.2 策略选择器

支持通过 CLI 或配置指定启用的策略子集：

```python
engine = SamplingEngine(config=SamplingConfig(
    enabled_strategies=["core_node", "argument_chain", "knowledge_boundary"]
))
```

### 13.3 自适应参数

未来可根据 `enrichment_meta.stats` 自动调整参数：
- EU 节点少（< 5）时降低 `core_indegree_threshold`
- eu_associations 为空时跳过 `cross_dimension` 策略
- 无 open/partial EU 时跳过 `knowledge_boundary` 策略
