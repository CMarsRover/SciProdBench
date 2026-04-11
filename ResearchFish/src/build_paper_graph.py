"""
build_paper_graph.py
--------------------
根据层级关系图 (hierarchy) 和引用图 (citation_graph) 构建完整的论文知识图谱。

合并两个数据源，调用 LLM 做引用→EU 节点对齐，输出 paper_stru_graph.json 格式。

输入:
  --hierarchy  _hierarchy_*.json   (EU 节点 + DAG 边)
  --graph      _citation_graph.json (引用文献 + anchor 信息)
  --config     API 配置 YAML
  --output     完整图谱 JSON

用法:
  python build_paper_graph.py \\
    --hierarchy output/xxx/vlm/xxx_hierarchy_NEW3.json \\
    --graph     output/xxx/vlm/xxx_citation_graph.json \\
    --config    config/gemini.yaml \\
    --output    output/xxx/vlm/xxx_paper_graph.json

  # 跳过 LLM 调用，仅合并结构
  python build_paper_graph.py \\
    --hierarchy ... --graph ... --config ... --output ... --skip-llm
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

import yaml
from openai import OpenAI

# ============================================================
# 常量
# ============================================================

DIMENSIONS = [
    "experiment", "claim", "mechanism", "evidence", "assumption",
    "boundary", "contrast", "open", "formulation",
]

DIMENSION_LABEL = {
    "experiment":  "Experiment",
    "claim":       "Claim",
    "mechanism":   "Mechanism",
    "evidence":    "Evidence",
    "assumption":  "Assumption",
    "boundary":    "Boundary",
    "contrast":    "Contrast",
    "open":        "OpenQuestion",
    "formulation": "Formulation",
}

DIMENSION_TO_HAS = {
    "experiment":  "HAS_EXPERIMENT",
    "claim":       "HAS_CLAIM",
    "mechanism":   "HAS_MECHANISM",
    "evidence":    "HAS_EVIDENCE",
    "assumption":  "HAS_ASSUMPTION",
    "boundary":    "HAS_BOUNDARY",
    "formulation": "HAS_FORMULATION",
    "contrast":    "HAS_CONTRAST",
    "open":        "HAS_OPEN_QUESTION",
}

CITATION_TYPE_TO_REL = {
    "supportive":  "CITED_SUPPORTING",
    "derivative":  "CITED_DERIVATIVE",
    "contrastive": "CITED_CONTRASTING",
}

HIERARCHY_EDGE_TYPES = {
    "produces", "requires", "supports", "updates",
    "replicates", "supersedes", "entails", "constrains",
    "limits", "formalizes", "refines", "contradicts",
    "rebuts", "grounds", "derives", "guides",
    "explains", "composes",
}

# ============================================================
# System Prompt — 维度定义与 bioinformatics_sys.yaml 一致
# ============================================================

SYSTEM_PROMPT = """\
你是科学文献认知对齐专家。

## 任务
给定 anchor paper 的 EpistemicUnit 节点列表（eu_nodes）和一组引用文献（refs），
判断每篇引用文献与哪些 EU 节点存在直接支撑关系。

## 九维度定义（与 bioinformatics_sys.yaml 一致）

| dimension   | 核心判断问题 | 典型触发词 |
|-------------|-------------|-----------|
| experiment  | 本文执行的**具体操作/流程**？描述"做了什么"（protocol, instrument, conditions, sample），不是"发现了什么"(→evidence)，不是"为什么有效"(→mechanism) | `we performed` / `we conducted` / `we measured` / `cells were treated with` / `we sequenced` / `we applied` / `we trained` / `protocol` / `assay` / `we evaluated on` |
| evidence    | 用于支撑或反驳某个 Claim 的**观测性事实**？来源：(1)本文实验数据/组间比较；(2)外部文献中的实验结论。只含数值/统计/观测，无因果解释 | `showed` / `measured` / `observed` / `p <` / `fold change` / `vs` / `compared to` / `higher than` / `increased` / `decreased` |
| claim       | 本文提出的**可证伪命题**？能用 yes/no 回答，可被 evidence 直接支撑或反驳 | `we show that` / `we demonstrate` / `our method achieves` / `results indicate that` / `outperforms` / `significantly improves` |
| mechanism   | **因果链条**：实体→活动→状态变化？回答"怎么发生的"，必须同时含有实体+活动/过程+状态变化 | `mediated by` / `leads to` / `via` / `causes` / `results in` / `enabled by` / `driven by` / `through the action of` |
| assumption  | 本文方法或结论依赖的、**本文内未验证**的前提条件？ | `we assume` / `assuming that` / `requires that` / `conditioned on` / `presupposes` / `provided that` |
| boundary    | 方法/结论的**局限性、失效条件、不适用场景**？包括对困难和挑战的描述 | `limitation` / `cannot` / `fails when` / `may not generalize` / `restricted to` / `challenging` / `a caveat is` |
| formulation | 本文对问题的**数学/计算形式化表达**？PATH A（数据→模型，formalizes）或 PATH B（公理→推导，derives） | `we formulate … as` / `can be modeled as` / `defined as an optimization` / `formally, given … we seek` |
| contrast    | 本文结论/方法与**外部文献/既有理论**的差异？比较对象来自本文之外；本文实验内的组间比较属于 evidence | `unlike [prior work]` / `in contrast to [prior work]` / `whereas [other researchers]` / `previous methods` / `existing approaches fail` |
| open        | 当前知识体系中**尚未解决**的问题，指向未来研究？ | `remains unclear` / `open question` / `future work` / `remains to be` / `warrants further investigation` |

**关键区分规则**：
- 实验内组间比较 → evidence，不是 contrast（contrast 必须涉及外部文献）
- 描述困难/挑战 → boundary，不是 mechanism
- 声称某机制存在但未表征 → open，不是 mechanism
- 性能/重要性断言 → claim，不是 mechanism

## 对齐三步判断法

### Step 1  先验检查
- 检查 ref_num（引用编号）是否出现在某个 EU 节点的 `citations` 列表中
- 如果出现 → 该 EU 节点是**强候选**，置信度基础 0.85

### Step 2  语义匹配
分析 citation_context（原文中引用该文献的句子）与各 EU 节点的 text：
- **概念重叠**：citation_context 的关键概念是否在 EU.text 中出现？
- **逻辑角色**：
  - 提供背景/支撑 → claim / evidence / mechanism
  - 提供方法基础 → experiment / formulation / evidence
  - 作为对比对象 → contrast
  - 指出局限性 → boundary

### Step 3  一致性验证
- citation_context 的语义角色 与 目标 EU dimension 是否一致？
- citation_type 与对齐目标是否一致？
  - supportive  → 倾向 claim / evidence / assumption / open
  - derivative  → 倾向 experiment / formulation / evidence
  - contrastive → 倾向 contrast / boundary / claim
- 不一致 → 不建立对齐

## 排除规则
1. **泛化背景引用**：citation_context 仅是 "[1-10] XX 是重要问题" 这类泛化句 → 不对齐
2. **概念不重叠**：核心概念在所有 EU.text 中均无对应 → 不对齐
3. **角色不匹配**：语义角色与目标 EU dimension 不符 → 不对齐
4. **批量引用**：包含 [1,2,3] 或 [1-5] 等批量引用且无法区分各引用贡献 → 置信度 ≤ 0.65

## 置信度标准

| 条件 | 范围 |
|------|------|
| ref_num 在 EU.citations + 语义高度匹配 | 0.90-0.98 |
| ref_num 在 EU.citations + 语义部分匹配 | 0.80-0.90 |
| 不在 citations 但语义高度匹配           | 0.75-0.85 |
| 不在 citations 且语义部分匹配           | 0.60-0.75 |
| 批量引用中的一个                        | ≤ 0.65    |

## 输入字段说明

- `eu_nodes[]`:
  - `local_id`  — 节点 ID（claim_1, evidence_2, experiment_3 …）
  - `dimension` — 9 维度之一
  - `text`      — 节点内容
  - `citations` — 原始引用编号（如 [27, 30]）

- `refs[]`:
  - `ref_num`          — 引用编号（1, 27 …）
  - `ref_id`           — 引用 ID（ref_1, ref_27 …）
  - `title`            — 文献标题
  - `citation_type`    — supportive / derivative / contrastive
  - `citation_context` — 原文中引用的上下文（**最重要**）
  - `abstract`         — 摘要（辅助）

## 输出格式

纯 JSON 数组，禁止 Markdown 代码块：

[
  {
    "ref_id": "ref_27",
    "alignments": [
      {
        "local_id": "evidence_1",
        "dimension": "evidence",
        "anchor_text": "从 citation_context 摘取的关键片段（<25词）",
        "confidence": 0.88,
        "reasoning": "一句话对齐依据"
      }
    ],
    "no_alignment_reason": null
  },
  {
    "ref_id": "ref_30",
    "alignments": [],
    "no_alignment_reason": "泛化背景引用，无具体概念对应"
  }
]

## 关键约束
1. 每篇文献对齐 0-3 个 EU 节点，宁缺毋滥
2. anchor_text 必须从 citation_context 中摘取，不能自造
3. 不确定时宁可不对齐（返回空 alignments + no_alignment_reason）
4. 禁止输出 Markdown 代码块，直接输出 JSON
"""

# ============================================================
# 数据加载
# ============================================================


def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_hierarchy(path: str):
    """加载 hierarchy 文件 → (paper_id, units, hierarchy_edges, layers)"""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))

    paper_id = raw.get("paper_id", Path(path).stem)

    units = []
    for u in raw.get("units", []):
        props = u.get("properties") or u
        citations_raw = props.get("citations", [])
        citations = []
        for c in citations_raw:
            s = str(c)
            citations.append(int(s) if s.isdigit() else s)

        units.append({
            "local_id":        props.get("local_id", ""),
            "dimension":       props.get("dimension", ""),
            "text":            props.get("text", ""),
            "source_section":  props.get("source_section", ""),
            "source_sent_ids": props.get("source_sent_ids", []),
            "trigger_phrase":  props.get("trigger_phrase", ""),
            "citations":       citations,
            "confidence":      props.get("confidence", 0.0),
        })

    hierarchy = raw.get("hierarchy", {})
    edges = hierarchy.get("edges", [])
    layers = hierarchy.get("layers", {})

    return paper_id, units, edges, layers


def load_citation_graph(path: str):
    """加载 citation_graph 文件 → (anchor_info, references)"""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    anchor = raw.get("anchor", {})

    refs = []
    for r in raw.get("references", []):
        p = r.get("paper", r)
        ref_num = r.get("ref_num", 0)
        ref_id = p.get("paper_id", f"ref_{ref_num}")
        if not ref_id.startswith("ref_"):
            ref_id = f"ref_{ref_id}"

        refs.append({
            "ref_num":                  ref_num,
            "ref_id":                   ref_id,
            "title":                    p.get("title", "")[:200],
            "doi":                      p.get("doi"),
            "year":                     p.get("year"),
            "venue":                    p.get("venue"),
            "authors":                  p.get("authors", []),
            "citation_type":            p.get("citation_type", "supportive"),
            "citation_type_confidence": p.get("citation_type_confidence"),
            "citation_type_reasoning":  (p.get("citation_type_reasoning") or "")[:400],
            "citation_context":         (p.get("citation_context") or "")[:500],
            "abstract":                 (p.get("abstract") or "")[:300],
            "raw_text":                 r.get("raw_text", ""),
        })

    return anchor, refs


def build_client(args):
    cfg = load_yaml(Path(args.config)) if args.config else {}
    api_key = cfg.get("api_key") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise EnvironmentError("请通过 --config 或环境变量设置 API key")

    model = args.model or cfg.get("model_name") or "gpt-4"
    base_url = cfg.get("api_base_url")
    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
    return client, model, base_url


# ============================================================
# 图节点 / 边构建
# ============================================================


def _eu_node_id(paper_id: str, dim: str, local_id: str) -> str:
    return f"{dim}:{paper_id}:{local_id}"


def build_paper_node(paper_id: str, anchor: dict) -> dict:
    return {
        "id": f"paper:{paper_id}",
        "labels": ["Paper"],
        "properties": {
            "paper_id": paper_id,
            "title":    anchor.get("title", ""),
            "abstract": anchor.get("abstract", ""),
            "year":     anchor.get("year"),
            "venue":    anchor.get("venue"),
        },
    }


def build_eu_nodes(paper_id: str, units: list[dict]) -> list[dict]:
    nodes = []
    for u in units:
        dim = u["dimension"]
        lid = u["local_id"]
        label = DIMENSION_LABEL.get(dim, dim.capitalize())
        nodes.append({
            "id": _eu_node_id(paper_id, dim, lid),
            "labels": ["EpistemicUnit", label],
            "properties": {
                "paper_id":       paper_id,
                "local_id":       lid,
                "dimension":      dim,
                "text":           u["text"],
                "source_section": u.get("source_section", ""),
                "source_sent_ids": u.get("source_sent_ids", []),
                "trigger_phrase": u.get("trigger_phrase", ""),
                "citations":      u.get("citations", []),
                "confidence":     u.get("confidence", 0.0),
            },
        })
    return nodes


def build_cited_paper_node(ref: dict) -> dict:
    return {
        "id": f"paper:{ref['ref_id']}",
        "labels": ["Paper", "CitedPaper"],
        "properties": {
            "paper_id":     ref["ref_id"],
            "ref_num":      ref["ref_num"],
            "title":        ref["title"],
            "doi":          ref.get("doi"),
            "year":         ref.get("year"),
            "venue":        ref.get("venue"),
            "raw_citation": ref.get("raw_text", ""),
            "abstract":     ref.get("abstract", ""),
        },
    }


def build_has_edges(paper_id: str, units: list[dict]) -> list[dict]:
    rels = []
    for u in units:
        dim = u["dimension"]
        lid = u["local_id"]
        rel_type = DIMENSION_TO_HAS.get(dim)
        if not rel_type:
            continue
        rels.append({
            "id":    f"rel:{paper_id}:{rel_type}:{lid}",
            "type":  rel_type,
            "start": f"paper:{paper_id}",
            "end":   _eu_node_id(paper_id, dim, lid),
            "properties": {"source": "hierarchy"},
        })
    return rels


def build_hierarchy_edges(paper_id: str, edges: list[dict],
                          unit_map: dict[str, dict]) -> list[dict]:
    """将 hierarchy DAG 边转换为 graph relationships（保留原方向和类型）"""
    rels = []
    for e in edges:
        src_lid = e.get("source", "")
        tgt_lid = e.get("target", "")
        rel_type = e.get("relation_type", "")

        if src_lid not in unit_map or tgt_lid not in unit_map:
            print(f"  [WARN] hierarchy edge skipped: {src_lid}->{tgt_lid} "
                  f"(node not found)")
            continue
        if rel_type not in HIERARCHY_EDGE_TYPES:
            print(f"  [WARN] unknown hierarchy edge type: {rel_type}")
            continue

        graph_type = rel_type.upper()
        src_u = unit_map[src_lid]
        tgt_u = unit_map[tgt_lid]
        src_id = _eu_node_id(paper_id, src_u["dimension"], src_lid)
        tgt_id = _eu_node_id(paper_id, tgt_u["dimension"], tgt_lid)

        props: dict = {
            "source":        "hierarchy",
            "confidence":    e.get("confidence", 0.0),
            "rationale":     e.get("rationale", ""),
            "evidence_text": e.get("evidence_text", ""),
            "relation_label": e.get("relation_label", ""),
        }
        attrs = e.get("attributes")
        if attrs:
            props["attributes"] = attrs

        rels.append({
            "id":         f"rel:{paper_id}:{graph_type}:{src_lid}->{tgt_lid}",
            "type":       graph_type,
            "start":      src_id,
            "end":        tgt_id,
            "properties": props,
        })
    return rels


def build_cites_edge(paper_id: str, ref: dict) -> dict:
    return {
        "id":    f"rel:{paper_id}:CITES:{ref['ref_id']}",
        "type":  "CITES",
        "start": f"paper:{paper_id}",
        "end":   f"paper:{ref['ref_id']}",
        "properties": {
            "source":                   "citation_graph",
            "citation_type":            ref["citation_type"],
            "citation_type_confidence": ref.get("citation_type_confidence"),
            "citation_type_reasoning":  ref.get("citation_type_reasoning", ""),
            "citation_context":         ref.get("citation_context", ""),
            "ref_num":                  ref["ref_num"],
        },
    }


def build_alignment_edges(paper_id: str, ref: dict,
                          alignments: list[dict],
                          unit_map: dict[str, dict]) -> list[dict]:
    rels = []
    ref_id = ref["ref_id"]
    ctype = ref.get("citation_type", "supportive")
    rel_type = CITATION_TYPE_TO_REL.get(ctype, "CITED_SUPPORTING")

    for a in alignments:
        lid = a["local_id"]
        if lid not in unit_map:
            continue
        u = unit_map[lid]
        eu_id = _eu_node_id(paper_id, u["dimension"], lid)

        rels.append({
            "id":    f"rel:{paper_id}:{rel_type}:{lid}->{ref_id}",
            "type":  rel_type,
            "start": eu_id,
            "end":   f"paper:{ref_id}",
            "properties": {
                "source":        "llm_alignment",
                "confidence":    a.get("confidence", 0.7),
                "anchor_text":   a.get("anchor_text", ""),
                "reasoning":     a.get("reasoning", ""),
                "citation_type": ctype,
            },
        })
    return rels


# ============================================================
# LLM 对齐
# ============================================================


def _call_llm(client, model: str, user_content: str) -> str:
    resp = client.chat.completions.create(
        model=model,
        temperature=0.1,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": user_content},
        ],
    )
    content = resp.choices[0].message.content
    if isinstance(content, list):
        return "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        ).strip()
    return (content or "").strip()


def _parse_llm_output(raw: str, batch: list[dict],
                       eu_nodes: list[dict]) -> list[dict]:
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = raw.strip()

    valid_ids = {e["local_id"] for e in eu_nodes}
    dim_map   = {e["local_id"]: e["dimension"] for e in eu_nodes}
    batch_ids = {r["ref_id"] for r in batch}

    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, list):
            raise ValueError("not a list")
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"    JSON parse error: {exc}")
        return _empty_batch(batch, "json_parse_error")

    result_map: dict[str, dict] = {}
    for item in parsed:
        if not isinstance(item, dict):
            continue
        rid = item.get("ref_id", "")
        if rid not in batch_ids or rid in result_map:
            continue

        aligns = []
        for a in item.get("alignments", []):
            if not isinstance(a, dict):
                continue
            lid = a.get("local_id", "")
            if lid not in valid_ids:
                continue
            try:
                conf = max(0.0, min(1.0, float(a.get("confidence", 0.7))))
            except (TypeError, ValueError):
                conf = 0.7
            aligns.append({
                "local_id":    lid,
                "dimension":   dim_map.get(lid, ""),
                "anchor_text": (a.get("anchor_text") or "")[:200].strip(),
                "confidence":  conf,
                "reasoning":   (a.get("reasoning") or "")[:200].strip(),
            })

        result_map[rid] = {
            "ref_id":              rid,
            "alignments":          aligns,
            "no_alignment_reason": item.get("no_alignment_reason"),
        }

    return [
        result_map.get(r["ref_id"], _empty_result(r, "missing_in_response"))
        for r in batch
    ]


def _empty_result(ref: dict, reason: str) -> dict:
    return {"ref_id": ref["ref_id"], "alignments": [],
            "no_alignment_reason": reason}


def _empty_batch(batch: list[dict], reason: str) -> list[dict]:
    return [_empty_result(r, reason) for r in batch]


def align_batch(client, model: str, batch: list[dict],
                eu_nodes: list[dict], max_retries: int = 3) -> list[dict]:
    eu_for_llm = [
        {"local_id": e["local_id"], "dimension": e["dimension"],
         "text": e["text"], "citations": e.get("citations", [])}
        for e in eu_nodes
    ]
    refs_for_llm = [
        {"ref_num": r["ref_num"], "ref_id": r["ref_id"],
         "title": r["title"], "citation_type": r["citation_type"],
         "citation_context": r["citation_context"],
         "abstract": r["abstract"]}
        for r in batch
    ]

    user_content = json.dumps(
        {"eu_nodes": eu_for_llm, "refs": refs_for_llm},
        ensure_ascii=False, indent=2,
    )

    for attempt in range(max_retries):
        try:
            raw = _call_llm(client, model, user_content)
            return _parse_llm_output(raw, batch, eu_nodes)
        except Exception as exc:
            print(f"    API error (attempt {attempt + 1}): {exc}")
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)

    print("    All retries failed → empty alignments")
    return _empty_batch(batch, "api_failed")


# ============================================================
# 主流程
# ============================================================


def main():
    ap = argparse.ArgumentParser(description="构建完整论文知识图谱")
    ap.add_argument("--hierarchy", required=True, help="Hierarchy JSON")
    ap.add_argument("--graph",     required=True, help="Citation graph JSON")
    ap.add_argument("--config",    required=True, help="API 配置 YAML")
    ap.add_argument("--output",    default="paper_graph.json")
    ap.add_argument("--batch_size", type=int, default=6)
    ap.add_argument("--model",     default=None)
    ap.add_argument("--delay",     type=float, default=1.0)
    ap.add_argument("--resume",    default=None, help="已有输出文件，断点续跑")
    ap.add_argument("--skip-llm",  action="store_true",
                    help="跳过 LLM 调用，仅合并结构")
    args = ap.parse_args()

    # ── 1. 加载 ──────────────────────────────────────────────
    print("Loading data...")
    paper_id, units, hier_edges, layers = load_hierarchy(args.hierarchy)
    anchor, refs = load_citation_graph(args.graph)
    unit_map = {u["local_id"]: u for u in units}

    print(f"  Paper ID:        {paper_id}")
    print(f"  EU nodes:        {len(units)}")
    print(f"  Hierarchy edges: {len(hier_edges)}")
    print(f"  References:      {len(refs)}")

    dim_counts = Counter(u["dimension"] for u in units)
    print("  Dimensions:      " + ", ".join(
        f"{d}={dim_counts[d]}" for d in DIMENSIONS if dim_counts.get(d)))

    total_cit = sum(len(u.get("citations", [])) for u in units)
    if total_cit:
        print(f"  Prior citations:  {total_cit}")
        for u in units:
            if u.get("citations"):
                print(f"    {u['local_id']}: {u['citations']}")
    print()

    # ── 2. 基础图 ────────────────────────────────────────────
    print("Building base graph...")
    nodes: list[dict] = []
    relationships: list[dict] = []

    nodes.append(build_paper_node(paper_id, anchor))
    nodes.extend(build_eu_nodes(paper_id, units))
    relationships.extend(build_has_edges(paper_id, units))
    relationships.extend(build_hierarchy_edges(paper_id, hier_edges, unit_map))

    print(f"  Nodes:         {len(nodes)}")
    print(f"  Relationships: {len(relationships)}")
    print()

    # ── 3. 引用对齐 ──────────────────────────────────────────
    all_align_results: list[dict] = []

    if args.skip_llm:
        print("Skipping LLM alignment (--skip-llm)")
    else:
        client, model_name, base_url = build_client(args)
        print(f"  Model: {model_name}")
        if base_url:
            print(f"  Base:  {base_url}")

        done_ids: set[str] = set()
        if args.resume and Path(args.resume).exists():
            prev = json.loads(Path(args.resume).read_text(encoding="utf-8"))
            prev_aligns = prev.get("alignment_details", [])
            done_ids = {a["ref_id"] for a in prev_aligns}
            all_align_results.extend(prev_aligns)
            print(f"  Resuming: {len(done_ids)} already done")

        pending = [r for r in refs if r["ref_id"] not in done_ids]
        print(f"  Pending: {len(pending)} refs")
        print()

        if pending:
            batches = [pending[i:i + args.batch_size]
                       for i in range(0, len(pending), args.batch_size)]
            for bi, batch in enumerate(batches):
                ids = [r["ref_id"] for r in batch]
                print(f"  Batch {bi+1}/{len(batches)}: {ids}")
                results = align_batch(client, model_name, batch, units)
                all_align_results.extend(results)

                for r in results:
                    h = len(r["alignments"])
                    reason = r.get("no_alignment_reason", "")
                    if h:
                        dims = [a["dimension"] for a in r["alignments"]]
                        print(f"    {r['ref_id']:12s} → {h} hits: {dims}")
                    else:
                        print(f"    {r['ref_id']:12s} → 0 ({reason[:40] or '-'})")

                # 每批写盘，防中断丢失
                _write_output(args.output, paper_id, args, units, hier_edges,
                              layers, nodes, relationships, refs,
                              all_align_results, unit_map, dim_counts,
                              incremental=True)

                if bi < len(batches) - 1:
                    time.sleep(args.delay)

    # ── 4. 引用节点 + 对齐边 ─────────────────────────────────
    print()
    print("Building citation nodes & edges...")
    ref_map = {r["ref_id"]: r for r in refs}
    seen: set[str] = set()

    for ar in all_align_results:
        rid = ar["ref_id"]
        ref = ref_map.get(rid)
        if not ref:
            continue
        if rid not in seen:
            nodes.append(build_cited_paper_node(ref))
            relationships.append(build_cites_edge(paper_id, ref))
            seen.add(rid)
        relationships.extend(
            build_alignment_edges(paper_id, ref, ar["alignments"], unit_map))

    for ref in refs:
        if ref["ref_id"] not in seen:
            nodes.append(build_cited_paper_node(ref))
            relationships.append(build_cites_edge(paper_id, ref))
            seen.add(ref["ref_id"])

    # ── 5. 写最终输出 ────────────────────────────────────────
    _write_output(args.output, paper_id, args, units, hier_edges, layers,
                  nodes, relationships, refs, all_align_results, unit_map,
                  dim_counts)

    # ── 6. 统计 ──────────────────────────────────────────────
    total_align_edges = sum(len(r["alignments"]) for r in all_align_results)
    print()
    print("=== 完成 ===")
    print(f"  节点:       {len(nodes)}")
    print(f"  关系:       {len(relationships)}")
    print(f"  对齐边:     {total_align_edges}")
    print(f"  输出:       {args.output}")

    if all_align_results:
        print()
        print("=== EU 节点被引用对齐命中 ===")
        hits = Counter()
        for r in all_align_results:
            for a in r["alignments"]:
                hits[a["local_id"]] += 1
        for lid, cnt in sorted(hits.items(), key=lambda x: -x[1]):
            print(f"  {lid:22s}: {cnt}")

        print()
        print("=== 对齐维度分布 ===")
        adim = Counter()
        for r in all_align_results:
            for a in r["alignments"]:
                adim[a["dimension"]] += 1
        for d in DIMENSIONS:
            if adim.get(d):
                print(f"  {d:15s}: {adim[d]}")


def _write_output(output_path, paper_id, args, units, hier_edges, layers,
                  nodes, relationships, refs, all_align_results, unit_map,
                  dim_counts, incremental=False):
    """写出完整图谱 JSON。incremental=True 时是中间保存，节点/边可能不完整。"""

    if incremental:
        inc_nodes = list(nodes)
        inc_rels  = list(relationships)
        ref_map = {r["ref_id"]: r for r in refs}
        seen = {n["id"].replace("paper:", "") for n in inc_nodes
                if "CitedPaper" in n.get("labels", [])}
        for ar in all_align_results:
            rid = ar["ref_id"]
            ref = ref_map.get(rid)
            if not ref:
                continue
            if rid not in seen:
                inc_nodes.append(build_cited_paper_node(ref))
                inc_rels.append(build_cites_edge(paper_id, ref))
                seen.add(rid)
            inc_rels.extend(
                build_alignment_edges(paper_id, ref, ar["alignments"],
                                      unit_map))
        out_nodes = inc_nodes
        out_rels  = inc_rels
    else:
        out_nodes = nodes
        out_rels  = relationships

    output = {
        "paper_id":     paper_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sources": {
            "hierarchy":      str(args.hierarchy),
            "citation_graph": str(args.graph),
        },
        "statistics": {
            "total_nodes":         len(out_nodes),
            "total_relationships": len(out_rels),
            "eu_nodes":            len(units),
            "hierarchy_edges":     len(hier_edges),
            "cited_papers":        len(refs),
            "alignment_edges":     sum(len(r["alignments"])
                                       for r in all_align_results),
            "dimensions":          dict(dim_counts),
        },
        "layers":              layers,
        "nodes":               out_nodes,
        "relationships":       out_rels,
        "alignment_details":   all_align_results,
    }

    Path(output_path).write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
