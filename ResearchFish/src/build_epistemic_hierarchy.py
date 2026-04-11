"""
构建 EpistemicUnit 层级关系 (DAG)。

基于已提取的 epistemic units，调用 LLM 分析 unit 之间的依赖关系，
构建有向无环图表示论文的知识结构。

用法:
  # 单篇处理
  python build_epistemic_hierarchy.py \
    --config config/gpt.yaml \
    --input output/10.1101_xxx/vlm/10.1101_xxx_epistemic_units_corrected.json

  # 批量处理
  python build_epistemic_hierarchy.py \
    --config config/gpt.yaml \
    --batch \
    --output-root output/ \
    --workers 4

  # 批量处理，跳过已存在
  python build_epistemic_hierarchy.py \
    --config config/gpt.yaml \
    --batch \
    --output-root output/ \
    --skip-existing
"""
from __future__ import annotations

import argparse
import json
import re
import threading
import time
import traceback
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from openai import OpenAI


# ============================================================
# 常量定义
# ============================================================

# 参与 DAG 构建的维度（含可产生边的所有维度）
DAG_DIMENSIONS = {
    "experiment", "evidence", "assumption", "boundary",
    "claim", "formulation", "mechanism", "contrast",
}

# 孤立维度（不参与 DAG 边构建，永远不产生边）
ISOLATED_DIMENSIONS = {"open"}

# 合法的关系类型及其约束（与 hierarchy_system.yaml 保持同步）
RELATION_CONSTRAINTS = {
    # Experiment 起点
    "produces":    {"source": {"experiment"},    "target": {"evidence"}},
    "requires":    {"source": {"experiment", "mechanism"}, "target": {"assumption"}},
    # Evidence 起点
    "supports":    {"source": {"evidence"},      "target": {"claim", "mechanism"}},
    "updates":     {"source": {"evidence"},      "target": {"assumption"}},
    "replicates":  {"source": {"evidence"},      "target": {"evidence"}},
    "supersedes":  {"source": {"evidence"},      "target": {"evidence"}},
    # Assumption 起点
    "entails":     {"source": {"assumption"},    "target": {"claim"}},
    # Boundary 起点
    "constrains":  {"source": {"boundary"},      "target": {"assumption"}},
    "limits":      {"source": {"boundary"},      "target": {"experiment"}},
    # Claim 起点
    "formalizes":  {"source": {"claim"},         "target": {"formulation"}},
    "refines":     {"source": {"claim"},         "target": {"claim"}},
    "contradicts": {"source": {"claim"},         "target": {"claim", "contrast"}},
    "rebuts":      {"source": {"claim"},         "target": {"claim", "contrast"}},
    "grounds":     {"source": {"claim"},         "target": {"assumption"}},
    # Formulation 起点
    "derives":     {"source": {"formulation"},   "target": {"claim"}},
    "guides":      {"source": {"formulation"},   "target": {"experiment"}},
    # Mechanism 起点
    "explains":    {"source": {"mechanism"},     "target": {"claim"}},
    "composes":    {"source": {"mechanism"},     "target": {"mechanism"}},
}

# 层级定义（用于 layers 输出）
LAYER_ORDER = [
    ("layer_0_foundation", {"assumption", "boundary"}),
    ("layer_1_operation", {"experiment"}),
    ("layer_2_observation", {"evidence"}),
    ("layer_3_assertion", {"claim", "mechanism"}),
    ("layer_4_formalization", {"formulation"}),
    ("layer_5_contrast", {"contrast"}),
]

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROMPT_PATH = _PROJECT_ROOT / "prompts" / "hierarchy_system.yaml"


# ============================================================
# 配置加载
# ============================================================

class Config:
    def __init__(self, model_name: str, api_key: str, api_base_url: str | None = None):
        self.model_name = model_name
        self.api_key = api_key
        self.api_base_url = api_base_url


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config(path: Path) -> Config:
    cfg = load_yaml(path)
    for k in ("model_name", "api_key"):
        if k not in cfg:
            raise ValueError(f"配置缺少字段: {k}")
    return Config(
        model_name=cfg["model_name"],
        api_key=cfg["api_key"],
        api_base_url=cfg.get("api_base_url"),
    )


def load_system_prompt(path: Path | None = None) -> str:
    p = path or DEFAULT_PROMPT_PATH
    if not p.exists():
        raise FileNotFoundError(f"System prompt 文件不存在: {p}")
    data = load_yaml(p)
    content = data.get("content", "")
    if not content:
        raise ValueError(f"System prompt 为空: {p}")
    return content


# ============================================================
# 数据处理
# ============================================================

def load_units_file(path: Path) -> dict[str, Any]:
    """加载 epistemic units JSON 文件"""
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def extract_units_for_prompt(data: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    """
    从原始数据中提取 units，分为 DAG 参与者和孤立节点。
    返回: (dag_units, isolated_units)
    """
    units = data.get("units", [])
    dag_units = []
    isolated_units = []

    for u in units:
        props = u.get("properties", {})
        dim = props.get("dimension", "").lower()

        unit_info = {
            "local_id": props.get("local_id", ""),
            "dimension": dim,
            "text": props.get("text", ""),
            "source_section": props.get("source_section", ""),
            "source_sent_ids": props.get("source_sent_ids", []),
            "trigger_phrase": props.get("trigger_phrase", ""),
            "citations": props.get("citations", []),
        }

        if dim in DAG_DIMENSIONS:
            dag_units.append(unit_info)
        elif dim in ISOLATED_DIMENSIONS:
            isolated_units.append(unit_info)

    return dag_units, isolated_units


def _summarize_present_dimensions(dag_units: list[dict]) -> str:
    """根据实际出现的维度，列出相关的合法边类型，引导 LLM 全面覆盖。"""
    dims_present = {u["dimension"] for u in dag_units}

    relevant_edges: list[str] = []
    for rel, c in RELATION_CONSTRAINTS.items():
        src_hit = c["source"] & dims_present
        tgt_hit = c["target"] & dims_present
        if src_hit and tgt_hit:
            for s in sorted(src_hit):
                for t in sorted(tgt_hit):
                    relevant_edges.append(f"  - {s} → {t} : **{rel}**")

    return "\n".join(relevant_edges) if relevant_edges else "  (无匹配)"


def build_user_prompt(dag_units: list[dict], paper_id: str) -> str:
    """构建用户 prompt，包含维度覆盖提示。"""
    units_json = json.dumps(dag_units, ensure_ascii=False, indent=2)
    edge_hint = _summarize_present_dimensions(dag_units)

    prompt = f"""请分析以下论文 (paper_id: {paper_id}) 的 EpistemicUnits，构建它们之间的层级依赖关系。

## 待分析的 Units（仅包含参与 DAG 的维度）

```json
{units_json}
```

## 当前 units 涉及的维度所允许的边类型

{edge_hint}

## 任务

1. **逐对扫描**：对每一对 units，判断是否存在上述合法边类型中的依赖关系
2. 特别注意以下容易遗漏的关系：
   - **boundary → experiment (limits)**：边界条件是否限制了某个实验的适用范围？
   - **boundary → assumption (constrains)**：边界条件是否约束了某个前提假设？
   - **experiment → assumption (requires)**：实验是否依赖某个未验证的前提？
   - **claim → contrast (contradicts / rebuts)**：本文的命题是否与外部文献的对比观点矛盾？
   - **evidence → assumption (updates)**：观测证据是否修正了某个前提？
3. 为每条边提供 evidence_text（从 unit text 中摘取的依据短语）
4. 输出符合约束的 edges JSON 数组

请直接输出 JSON 数组，不要有其他文字。"""

    return prompt


def build_supplement_prompt(
    dag_units: list[dict],
    existing_edges: list[dict],
    paper_id: str,
) -> str | None:
    """基于 Pass 1 结果，分析覆盖缺口并构建补全 prompt。

    如果没有可补全的缺口则返回 None。
    """
    unit_dims = {u["local_id"]: u["dimension"] for u in dag_units}

    connected: set[str] = set()
    existing_pairs: set[tuple[str, str]] = set()
    for e in existing_edges:
        connected.add(e["source"])
        connected.add(e["target"])
        existing_pairs.add((e["source"], e["target"]))

    orphan_units = [u for u in dag_units if u["local_id"] not in connected]

    # 分析缺失的维度对覆盖
    dims_present = {u["dimension"] for u in dag_units}
    existing_dim_pairs: set[tuple[str, str]] = set()
    for e in existing_edges:
        s_dim = unit_dims.get(e["source"], "")
        t_dim = unit_dims.get(e["target"], "")
        if s_dim and t_dim:
            existing_dim_pairs.add((s_dim, t_dim))

    missing_dim_pairs: list[str] = []
    for rel, c in RELATION_CONSTRAINTS.items():
        for s in sorted(c["source"] & dims_present):
            for t in sorted(c["target"] & dims_present):
                if (s, t) not in existing_dim_pairs:
                    missing_dim_pairs.append(f"  - {s} → {t} : **{rel}**")

    if not orphan_units and not missing_dim_pairs:
        return None

    edges_summary = json.dumps(
        [{"source": e["source"], "target": e["target"],
          "relation_type": e["relation_type"], "confidence": e["confidence"]}
         for e in existing_edges],
        ensure_ascii=False, indent=2,
    )

    orphan_json = json.dumps(orphan_units, ensure_ascii=False, indent=2) if orphan_units else "（无）"
    missing_pairs_str = "\n".join(missing_dim_pairs) if missing_dim_pairs else "（无）"

    all_units_json = json.dumps(dag_units, ensure_ascii=False, indent=2)

    prompt = f"""## 补全任务 — 论文 {paper_id}

第一轮分析已产出以下边，但可能存在遗漏。请仔细审查并**仅输出被遗漏的补充边**。

### 所有 Units

```json
{all_units_json}
```

### 第一轮已识别的边

```json
{edges_summary}
```

### 孤立节点（未与任何边连接）

{orphan_json}

### 尚未覆盖的维度对（可能存在遗漏的边类型）

{missing_pairs_str}

### 要求

1. **逐一审查**每个孤立节点：是否应与某个已有节点建立依赖？
   - 如果确实没有合理关系，可以不连——宁缺毋滥
2. **检查缺失维度对**：上述维度对之间是否存在尚未建立的合法边？
3. confidence < 0.5 的边不要输出
4. **不要重复**第一轮已有的边
5. 为每条边提供 evidence_text（从 unit text 中摘取）

输出格式：JSON 数组，仅包含补充边。若无遗漏，输出空数组 `[]`。"""

    return prompt


# ============================================================
# LLM 调用
# ============================================================

def call_llm(
    cfg: Config,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.15,
    max_tokens: int = 32768,
    _max_retries: int = 2,
) -> str:
    """调用 LLM 获取响应。

    Gemini thinking 模型的思考 token 会占用 max_tokens 预算，
    当检测到截断 (finish_reason == 'length') 时自动加倍重试。
    """
    client_kwargs: dict[str, Any] = {"api_key": cfg.api_key}
    if cfg.api_base_url:
        client_kwargs["base_url"] = cfg.api_base_url

    client = OpenAI(**client_kwargs)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    current_max = max_tokens
    for attempt in range(_max_retries + 1):
        resp = client.chat.completions.create(
            model=cfg.model_name,
            messages=messages,
            max_tokens=current_max,
            temperature=temperature,
        )

        content = resp.choices[0].message.content or ""
        finish_reason = getattr(resp.choices[0], "finish_reason", None)

        if finish_reason == "length":
            if attempt < _max_retries:
                current_max = min(current_max * 2, 131072)
                print(f"[WARN] 响应被截断 (finish_reason=length, len={len(content)})，"
                      f"增大 max_tokens={current_max} 重试 ({attempt + 1}/{_max_retries})")
                continue
            else:
                print(f"[WARN] 响应仍被截断 (finish_reason=length, len={len(content)})，"
                      f"已达最大重试次数")
        break

    return content


def infer_relation_type(source_dim: str, target_dim: str, raw_relation: str) -> str:
    """根据源和目标维度推断正确的关系类型。

    优先保留 LLM 给出的关系类型（若通过约束校验）；
    否则根据维度对回退到默认关系。
    """
    # 如果 LLM 给的关系类型是合法的，检查是否匹配维度约束
    if raw_relation in RELATION_CONSTRAINTS:
        constraints = RELATION_CONSTRAINTS[raw_relation]
        if source_dim in constraints["source"] and target_dim in constraints["target"]:
            return raw_relation

    # 维度对到 *默认* 关系类型的回退映射（一个维度对可能合法对应多种关系，
    # 此处仅选最常见的作为回退；LLM 给出的其他合法类型在上面已被保留）
    _dim_pair_fallback: dict[tuple[str, str], str] = {
        ("experiment", "evidence"):    "produces",
        ("experiment", "assumption"):  "requires",
        ("evidence", "claim"):         "supports",
        ("evidence", "mechanism"):     "supports",
        ("evidence", "assumption"):    "updates",
        ("evidence", "evidence"):      "replicates",
        ("assumption", "claim"):       "entails",
        ("boundary", "assumption"):    "constrains",
        ("boundary", "experiment"):    "limits",
        ("claim", "formulation"):      "formalizes",
        ("claim", "claim"):            "refines",
        ("claim", "contrast"):         "contradicts",
        ("claim", "assumption"):       "grounds",
        ("formulation", "claim"):      "derives",
        ("formulation", "experiment"): "guides",
        ("mechanism", "claim"):        "explains",
        ("mechanism", "mechanism"):    "composes",
        ("mechanism", "assumption"):   "requires",
    }

    inferred = _dim_pair_fallback.get((source_dim, target_dim))
    if inferred:
        return inferred

    return raw_relation


def normalize_edge(edge: dict, unit_dimensions: dict[str, str] | None = None) -> dict:
    """规范化边的字段名，保留 LLM 产出的所有语义字段。"""
    source = edge.get("source") or edge.get("from") or edge.get("src") or ""
    target = edge.get("target") or edge.get("to") or edge.get("dst") or edge.get("dest") or ""
    rel_type = edge.get("relation_type") or edge.get("relation") or edge.get("type") or edge.get("rel") or ""

    confidence = edge.get("confidence") or edge.get("conf") or edge.get("score") or 0.75
    if isinstance(confidence, str):
        try:
            confidence = float(confidence)
        except ValueError:
            confidence = 0.75

    rationale = edge.get("rationale") or edge.get("reason") or edge.get("explanation") or ""
    evidence_text = edge.get("evidence_text") or edge.get("evidence") or ""
    attributes = edge.get("attributes") or {}
    if not isinstance(attributes, dict):
        attributes = {}

    if unit_dimensions:
        source_dim = unit_dimensions.get(source, "")
        target_dim = unit_dimensions.get(target, "")
        if source_dim and target_dim:
            rel_type = infer_relation_type(source_dim, target_dim, rel_type)

    result = {
        "source": source,
        "target": target,
        "relation_type": rel_type,
        "attributes": attributes,
        "confidence": confidence,
        "evidence_text": evidence_text,
        "rationale": rationale,
    }
    return result


def _strip_thinking_tags(text: str) -> str:
    """移除 thinking model 的 <think>...</think> / <thinking>...</thinking> 块"""
    text = re.sub(r"<think(?:ing)?>[\s\S]*?</think(?:ing)?>", "", text, flags=re.IGNORECASE)
    return text.strip()


def _repair_truncated_json_array(text: str) -> list[dict] | None:
    """尝试修复被截断的 JSON 数组。

    当 LLM 输出因 max_tokens 不足而截断时，JSON 数组可能不完整。
    此函数尝试从截断文本中提取所有已完整的 JSON 对象。
    """
    start = text.find("[")
    if start == -1:
        return None

    # 逐个提取完整的 JSON 对象
    objects: list[dict] = []
    i = start + 1

    while i < len(text):
        # 跳过空白和逗号
        while i < len(text) and text[i] in " \t\n\r,":
            i += 1
        if i >= len(text) or text[i] == "]":
            break
        if text[i] != "{":
            break

        # 找到匹配的 }
        depth = 0
        in_str = False
        escaped = False
        obj_start = i
        for j in range(i, len(text)):
            ch = text[j]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[obj_start:j + 1])
                        if isinstance(obj, dict):
                            objects.append(obj)
                    except json.JSONDecodeError:
                        pass
                    i = j + 1
                    break
        else:
            # 没找到匹配的 }，说明当前对象被截断
            break

    return objects if objects else None


def parse_edges_from_response(response: str) -> list[dict]:
    """从 LLM 响应中解析 edges JSON"""
    text = _strip_thinking_tags(response).strip()
    raw_edges = []

    # 尝试直接解析
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            raw_edges = parsed
    except json.JSONDecodeError:
        pass

    if not raw_edges:
        # 尝试提取 ```json ... ``` 代码块
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
        if match:
            try:
                parsed = json.loads(match.group(1))
                if isinstance(parsed, list):
                    raw_edges = parsed
            except json.JSONDecodeError:
                pass

    if not raw_edges:
        # 尝试提取第一个 JSON 数组
        start = text.find("[")
        if start != -1:
            depth = 0
            in_str = False
            escaped = False
            for i in range(start, len(text)):
                ch = text[i]
                if in_str:
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == '"':
                        in_str = False
                    continue
                if ch == '"':
                    in_str = True
                    continue
                if ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        try:
                            raw_edges = json.loads(text[start:i + 1])
                        except json.JSONDecodeError:
                            pass
                        break

    if not raw_edges:
        # 最后手段：尝试修复截断的 JSON（thinking 模型常见）
        repaired = _repair_truncated_json_array(text)
        if repaired:
            raw_edges = repaired
            print(f"[INFO] 从截断的 JSON 中恢复了 {len(raw_edges)} 条边")
        else:
            print(f"[WARN] 无法解析 LLM 响应为 JSON 数组 (len={len(text)}, "
                  f"starts_with_bracket={text[:1]=='['}, "
                  f"preview={repr(text[:200])})")
            return []

    # 规范化所有边（此处不进行维度推断，稍后在有维度信息时再修正）
    return [normalize_edge(e, None) for e in raw_edges]


# ============================================================
# DAG 验证与后处理
# ============================================================

def deduplicate_edges(edges: list[dict]) -> list[dict]:
    """对 (source, target) 相同的边去重，保留 confidence 最高的一条。"""
    best: dict[tuple[str, str], dict] = {}
    for e in edges:
        key = (e["source"], e["target"])
        existing = best.get(key)
        if existing is None or e.get("confidence", 0) > existing.get("confidence", 0):
            best[key] = e
    return list(best.values())


def validate_edge(edge: dict, unit_ids: set[str], unit_dimensions: dict[str, str]) -> bool:
    """验证单条边的合法性"""
    source = edge.get("source", "")
    target = edge.get("target", "")
    rel_type = edge.get("relation_type", "")

    # 自环
    if source == target:
        return False

    # 检查节点存在
    if source not in unit_ids or target not in unit_ids:
        return False

    # 检查关系类型合法
    if rel_type not in RELATION_CONSTRAINTS:
        return False

    # 检查维度约束
    constraints = RELATION_CONSTRAINTS[rel_type]
    source_dim = unit_dimensions.get(source, "")
    target_dim = unit_dimensions.get(target, "")

    if source_dim not in constraints["source"]:
        return False
    if target_dim not in constraints["target"]:
        return False

    # 检查置信度
    confidence = edge.get("confidence", 0)
    if not isinstance(confidence, (int, float)) or confidence < 0.5:
        return False

    return True


def detect_cycles(edges: list[dict]) -> list[list[str]]:
    """检测图中的环，返回所有环的列表"""
    # 构建邻接表
    graph = defaultdict(list)
    for e in edges:
        graph[e["source"]].append(e["target"])

    # DFS 检测环
    WHITE, GRAY, BLACK = 0, 1, 2
    color = defaultdict(int)
    cycles = []

    def dfs(node: str, path: list[str]) -> None:
        color[node] = GRAY
        path.append(node)

        for neighbor in graph[node]:
            if color[neighbor] == GRAY:
                # 找到环
                cycle_start = path.index(neighbor)
                cycles.append(path[cycle_start:] + [neighbor])
            elif color[neighbor] == WHITE:
                dfs(neighbor, path)

        path.pop()
        color[node] = BLACK

    all_nodes = set(graph.keys())
    for e in edges:
        all_nodes.add(e["target"])

    for node in all_nodes:
        if color[node] == WHITE:
            dfs(node, [])

    return cycles


def break_cycles(edges: list[dict], max_iterations: int = 50) -> tuple[list[dict], int]:
    """迭代式移除环中置信度最低的边，直到图无环。

    返回 (无环边列表, 被移除的边总数)。
    """
    total_removed = 0
    for _ in range(max_iterations):
        cycles = detect_cycles(edges)
        if not cycles:
            break

        edges_to_remove: set[int] = set()
        for cycle in cycles:
            cycle_edges: list[tuple[int, float]] = []
            for i in range(len(cycle) - 1):
                src, tgt = cycle[i], cycle[i + 1]
                for idx, e in enumerate(edges):
                    if idx not in edges_to_remove and e["source"] == src and e["target"] == tgt:
                        cycle_edges.append((idx, e.get("confidence", 0)))
                        break
            if cycle_edges:
                weakest_idx = min(cycle_edges, key=lambda x: x[1])[0]
                edges_to_remove.add(weakest_idx)

        if not edges_to_remove:
            break
        total_removed += len(edges_to_remove)
        edges = [e for i, e in enumerate(edges) if i not in edges_to_remove]

    return edges, total_removed


def compute_layers(units: list[dict], edges: list[dict]) -> dict[str, list[str]]:
    """根据拓扑排序计算层级分组"""
    layers = {name: [] for name, _ in LAYER_ORDER}
    layers["isolated"] = []

    unit_dims = {u["local_id"]: u["dimension"] for u in units}
    connected = set()

    for e in edges:
        connected.add(e["source"])
        connected.add(e["target"])

    for u in units:
        uid = u["local_id"]
        dim = u["dimension"]

        if dim in ISOLATED_DIMENSIONS:
            layers["isolated"].append(uid)
            continue

        # 根据维度分配到对应层
        assigned = False
        for layer_name, dims in LAYER_ORDER:
            if dim in dims:
                layers[layer_name].append(uid)
                assigned = True
                break

        if not assigned and uid not in connected:
            layers["isolated"].append(uid)

    return layers


def find_roots_and_leaves(edges: list[dict], all_unit_ids: set[str]) -> tuple[list[str], list[str], list[str]]:
    """找到 DAG 的根节点和叶节点"""
    sources = set()
    targets = set()

    for e in edges:
        sources.add(e["source"])
        targets.add(e["target"])

    connected = sources | targets
    roots = list(sources - targets)
    leaves = list(targets - sources)
    orphans = list(all_unit_ids - connected)

    return roots, leaves, orphans


# ============================================================
# 主处理流程
# ============================================================

def process_single_paper(
    input_path: Path,
    output_path: Path,
    cfg: Config,
    system_prompt: str,
    config_path: str = "",
) -> dict[str, Any]:
    """处理单篇论文"""
    # 1. 加载数据
    data = load_units_file(input_path)
    paper_id = data.get("paper_id", input_path.stem)

    # 2. 提取 units
    dag_units, isolated_units = extract_units_for_prompt(data)
    all_units = dag_units + isolated_units

    if not dag_units:
        print(f"[WARN] {paper_id}: 没有可参与 DAG 的 units")
        edges = []
    else:
        unit_ids = {u["local_id"] for u in all_units}
        unit_dimensions = {u["local_id"]: u["dimension"] for u in all_units}

        def _correct_and_validate(raw: list[dict]) -> list[dict]:
            out = []
            for e in raw:
                s_dim = unit_dimensions.get(e["source"], "")
                t_dim = unit_dimensions.get(e["target"], "")
                if s_dim and t_dim:
                    e["relation_type"] = infer_relation_type(s_dim, t_dim, e["relation_type"])
                if validate_edge(e, unit_ids, unit_dimensions):
                    out.append(e)
            return out

        # --- Pass 1: 主生成（含重试） ---
        user_prompt = build_user_prompt(dag_units, paper_id)
        resp1 = call_llm(cfg, system_prompt, user_prompt)
        edges_p1 = _correct_and_validate(parse_edges_from_response(resp1))

        if not edges_p1 and len(dag_units) >= 2:
            print(f"[WARN] {paper_id}: Pass 1 → 0 edges (有 {len(dag_units)} 个 DAG units)，重试...")
            resp1 = call_llm(cfg, system_prompt, user_prompt, max_tokens=65536)
            edges_p1 = _correct_and_validate(parse_edges_from_response(resp1))

        print(f"[INFO] {paper_id}: Pass 1 → {len(edges_p1)} valid edges")

        # --- Pass 2: 补全 ---
        supp_prompt = build_supplement_prompt(dag_units, edges_p1, paper_id)
        if supp_prompt is not None:
            resp2 = call_llm(cfg, system_prompt, supp_prompt)
            edges_p2 = _correct_and_validate(parse_edges_from_response(resp2))
            print(f"[INFO] {paper_id}: Pass 2 → {len(edges_p2)} supplementary edges")
        else:
            edges_p2 = []
            print(f"[INFO] {paper_id}: Pass 2 → skipped (full coverage)")

        # --- 合并 & 去重 ---
        merged = deduplicate_edges(edges_p1 + edges_p2)

        # --- 去环 ---
        edges, n_removed = break_cycles(merged)
        if n_removed:
            print(f"[INFO] {paper_id}: 移除 {n_removed} 条弱边以消除环")

        remaining_cycles = detect_cycles(edges)
        is_dag = len(remaining_cycles) == 0

    # 7. 计算统计信息
    unit_ids = {u["local_id"] for u in all_units}
    units_by_dim = defaultdict(int)
    for u in all_units:
        units_by_dim[u["dimension"]] += 1

    edges_by_type = defaultdict(int)
    for e in edges:
        edges_by_type[e["relation_type"]] += 1

    # 8. 计算层级和验证信息
    layers = compute_layers(all_units, edges)
    roots, leaves, orphans = find_roots_and_leaves(edges, unit_ids)

    # 9. 添加 relation_label
    relation_labels = {
        "produces":    "实验产生证据",
        "supports":    "证据支撑命题/机制",
        "updates":     "证据修正前提",
        "replicates":  "证据复现验证",
        "supersedes":  "证据取代旧证据",
        "entails":     "前提演绎推论",
        "constrains":  "边界限定前提",
        "formalizes":  "命题精确化",
        "requires":    "依赖前提",
        "limits":      "边界限制实验",
        "derives":     "公式演绎命题",
        "guides":      "公式指导实验",
        "refines":     "命题层级细化",
        "contradicts": "命题互相矛盾",
        "rebuts":      "命题反驳",
        "grounds":     "命题奠基前提",
        "explains":    "机制解释命题",
        "composes":    "子机制组成母机制",
    }

    for e in edges:
        e["relation_label"] = relation_labels.get(e["relation_type"], e["relation_type"])

    # 10. 构建输出
    result = {
        "paper_id": paper_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generator": {
            "model": cfg.model_name,
            "config": config_path,
            "prompt_version": "2.0",
        },
        "source_file": input_path.name,
        "statistics": {
            "total_units": len(all_units),
            "units_by_dimension": dict(units_by_dim),
            "total_edges": len(edges),
            "edges_by_type": dict(edges_by_type),
        },
        "units": all_units,
        "hierarchy": {
            "edges": edges,
            "layers": layers,
            "validation": {
                "is_dag": is_dag if dag_units else True,
                "has_cycles": not (is_dag if dag_units else True),
                "orphan_units": orphans,
                "root_units": roots,
                "leaf_units": leaves,
            },
        },
        "_review": {
            "expert_verified": False,
            "expert_notes": None,
            "verified_at": None,
        },
    }

    # 11. 保存输出
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"[OK] {paper_id}: {len(edges)} edges, output: {output_path}")
    return result


# ============================================================
# 批量处理
# ============================================================

class ProgressTracker:
    def __init__(self, total: int):
        self._lock = threading.Lock()
        self.total = total
        self.done = 0
        self.ok = 0
        self.failed = 0
        self.skipped = 0
        self._start = time.monotonic()

    def mark_ok(self, name: str, edges: int) -> None:
        with self._lock:
            self.done += 1
            self.ok += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] OK  {name} ({edges} edges) ({elapsed:.0f}s)")

    def mark_fail(self, name: str, err: str) -> None:
        with self._lock:
            self.done += 1
            self.failed += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] FAIL {name} ({elapsed:.0f}s)")
            print(f"  error: {err[:200]}")

    def mark_skip(self, name: str) -> None:
        with self._lock:
            self.skipped += 1

    def summary(self) -> str:
        elapsed = time.monotonic() - self._start
        return (
            f"\n{'=' * 60}\n"
            f"  Total:   {self.total}\n"
            f"  OK:      {self.ok}\n"
            f"  Failed:  {self.failed}\n"
            f"  Skipped: {self.skipped}\n"
            f"  Elapsed: {elapsed:.1f}s\n"
            f"{'=' * 60}"
        )


def discover_batch_tasks(
    output_root: Path,
    input_suffix: str = "_epistemic_units_corrected.json",
    output_suffix: str = "_hierarchy.json",
    skip_existing: bool = True,
) -> list[dict[str, Path]]:
    """发现批量任务"""
    tasks = []
    all_inputs = sorted(output_root.rglob(f"*{input_suffix}"))

    for input_path in all_inputs:
        output_name = input_path.name.replace(input_suffix, output_suffix)
        output_path = input_path.parent / output_name

        if skip_existing and output_path.exists():
            continue

        tasks.append({
            "input_path": input_path,
            "output_path": output_path,
        })

    return tasks


def run_batch_task(
    task: dict[str, Path],
    cfg: Config,
    system_prompt: str,
    config_path: str,
    tracker: ProgressTracker,
) -> None:
    """运行单个批量任务"""
    name = task["input_path"].name
    try:
        result = process_single_paper(
            input_path=task["input_path"],
            output_path=task["output_path"],
            cfg=cfg,
            system_prompt=system_prompt,
            config_path=config_path,
        )
        tracker.mark_ok(name, result["statistics"]["total_edges"])
    except Exception as e:
        tracker.mark_fail(name, f"{type(e).__name__}: {e}")
        traceback.print_exc()


# ============================================================
# 命令行入口
# ============================================================

def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="构建 EpistemicUnit 层级关系 (DAG)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--config",
        required=True,
        type=Path,
        help="模型配置文件 (gpt.yaml / gemini.yaml / Claude.yaml)",
    )
    ap.add_argument(
        "--sys-prompt",
        type=Path,
        default=None,
        help=f"System prompt YAML (default: {DEFAULT_PROMPT_PATH})",
    )
    ap.add_argument(
        "--input",
        type=Path,
        default=None,
        help="单篇模式：输入的 *_epistemic_units_corrected.json 文件",
    )
    ap.add_argument(
        "--output",
        type=Path,
        default=None,
        help="单篇模式：输出的 *_hierarchy.json 文件（默认与输入同目录）",
    )
    ap.add_argument(
        "--batch",
        action="store_true",
        help="批量模式：处理 output-root 下所有文件",
    )
    ap.add_argument(
        "--output-root",
        type=Path,
        default=Path("output"),
        help="批量模式：输出根目录 (default: output)",
    )
    ap.add_argument(
        "--workers",
        type=int,
        default=3,
        help="批量模式：并发线程数 (default: 3)",
    )
    ap.add_argument(
        "--skip-existing",
        action="store_true",
        help="批量模式：跳过已存在的输出文件",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="批量模式：只列出任务，不实际执行",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=0,
        help="批量模式：限制处理数量 (0=不限)",
    )
    return ap.parse_args()


def main() -> None:
    args = parse_args()

    # 加载配置
    cfg = load_config(args.config)
    system_prompt = load_system_prompt(args.sys_prompt)
    config_path = str(args.config)

    if args.batch:
        # 批量模式
        tasks = discover_batch_tasks(
            output_root=args.output_root,
            skip_existing=args.skip_existing,
        )

        if args.limit > 0:
            tasks = tasks[:args.limit]

        print(f"[INFO] 发现 {len(tasks)} 个待处理任务 (workers={args.workers})")

        if args.dry_run:
            for i, t in enumerate(tasks, 1):
                print(f"  {i:3d}. {t['input_path']}")
            print(f"\n[DRY-RUN] 将处理 {len(tasks)} 个文件，使用 {args.workers} 个线程")
            return

        if not tasks:
            print("[INFO] 没有需要处理的任务")
            return

        tracker = ProgressTracker(len(tasks))

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(
                    run_batch_task, task, cfg, system_prompt, config_path, tracker
                ): task
                for task in tasks
            }
            try:
                for fut in as_completed(futures):
                    fut.result()
            except KeyboardInterrupt:
                print("\n[INTERRUPTED] 等待运行中的任务完成...")
                pool.shutdown(wait=True, cancel_futures=True)

        print(tracker.summary())

    else:
        # 单篇模式
        if not args.input:
            raise ValueError("单篇模式需要提供 --input 参数")

        if not args.input.exists():
            raise FileNotFoundError(f"输入文件不存在: {args.input}")

        output_path = args.output
        if not output_path:
            output_path = args.input.parent / args.input.name.replace(
                "_epistemic_units_corrected.json", "_hierarchy.json"
            )

        process_single_paper(
            input_path=args.input,
            output_path=output_path,
            cfg=cfg,
            system_prompt=system_prompt,
            config_path=config_path,
        )


if __name__ == "__main__":
    main()
