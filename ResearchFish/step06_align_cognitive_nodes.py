"""
align_cognitive_nodes.py
------------------------
用 LLM（Claude API）对 69 篇引用文献做语义对齐：
判断每篇文献的 citation_context 最直接支持哪些 EpistemicUnit 节点。

用法：
  export ANTHROPIC_API_KEY=sk-ant-...
  python align_cognitive_nodes.py \
    --eu   10_1101_2020_09_11_292474_epistemic_units_corrected.json \
    --graph 10_1101_2020_09_11_292474_v2_graph_Final.json \
    --output cognitive_nodes_aligned_llm.json \
    --batch_size 8 \
    --model claude-sonnet-4-20250514

输出：
  cognitive_nodes_aligned_llm.json  （格式与 cognitive_nodes_aligned_final.json 一致）
"""

import json
import os
import time
import argparse
import re
from pathlib import Path
from anthropic import Anthropic
from openai import OpenAI
import yaml

# ─────────────────────────────────────────
# System prompt
# ─────────────────────────────────────────

SYSTEM_PROMPT = """你是科学文献认识论对齐器。

任务：给定一组引用文献（refs）和 anchor paper 的 EpistemicUnit 节点列表（eu_nodes），
逐篇判断每篇文献的 citation_context 最直接支持哪些 EU 节点，填充 cognitive_nodes。

## 输入字段说明
- ref.citation_type: 文献与 anchor 的整体关系（supportive / derivative / contrastive）
- ref.citation_context: 原文中引用该文献的上下文句子（最重要的输入）
- ref.citation_type_reasoning: 为什么这样归类的解释
- ref.abstract: 该文献自身摘要（辅助判断）
- eu_nodes: anchor paper 的 EpistemicUnit 节点，每个节点有 local_id / dimension / text

## 对齐规则
1. 只填充语义真正匹配的节点（每篇文献 0-3 个），不相关的留空数组
2. 判断依据优先顺序：citation_context > reasoning > abstract
3. anchor_text 必须从 citation_context 或 reasoning 中摘取（< 25 词），不能自造
4. confidence：
   - derivative 文献命中 mechanism/formulation/claim → 0.85-0.95
   - supportive 文献命中 claim/assumption/open → 0.70-0.85
   - contrastive 文献命中 contrast/boundary → 0.85-0.98
   - 其他情况酌情降低
5. 若 citation_context 是多篇文献共用的泛化背景句（如"[1-8]"批量引用），
   命中置信度不超过 0.72，且 anchor_text 只取最相关片段

## 输出格式（纯 JSON 数组，禁止 Markdown 代码块）
[
  {
    "ref_id": "ref_X",
    "citation_type": "<原始 citation_type>",
    "cognitive_nodes": {
      "claim":       [{"local_id": "claim_1", "anchor_text": "...", "confidence": 0.90}],
      "mechanism":   [],
      "evidence":    [],
      "assumption":  [],
      "boundary":    [],
      "contrast":    [],
      "open":        [],
      "formulation": []
    },
    "alignment_reasoning": "一句话说明对齐逻辑",
    "alignment_source": "llm"
  }
]"""


# ─────────────────────────────────────────
# 数据加载
# ─────────────────────────────────────────

def load_inputs(eu_path: str, graph_path: str):
    eu_raw    = json.loads(Path(eu_path).read_text(encoding="utf-8"))
    graph_raw = json.loads(Path(graph_path).read_text(encoding="utf-8"))
    paper_id = eu_raw.get("paper_id") or Path(eu_path).stem.replace("_epistemic_units_corrected", "")

    eu_nodes = [
        {
            "local_id":  u["properties"]["local_id"],
            "dimension": u["properties"]["dimension"],
            "text":      u["properties"]["text"],
        }
        for u in eu_raw["units"]
    ]

    refs = []
    for r in graph_raw["references"]:
        p = r["paper"]
        refs.append({
            "ref_id":                  p["paper_id"],
            "title":                   p.get("title", ""),
            "citation_type":           p.get("citation_type", "supportive"),
            "citation_context":        (p.get("citation_context") or "")[:400],
            "citation_type_reasoning": (p.get("citation_type_reasoning") or "")[:400],
            "abstract":                (p.get("abstract") or "")[:250],
        })

    return paper_id, eu_nodes, refs


def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def build_client_and_model(args):
    cfg = load_yaml(Path(args.config)) if args.config else {}
    api_key = (
        cfg.get("api_key")
        or os.environ.get("ANTHROPIC_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
    )
    if not api_key:
        raise EnvironmentError("请通过 --config 或环境变量设置 API key")

    model = args.model or cfg.get("model_name") or "claude-sonnet-4-20250514"
    base_url = cfg.get("api_base_url")
    provider = cfg.get("provider", "anthropic")

    if base_url:
        client = OpenAI(api_key=api_key, base_url=base_url)
        backend = "openai_proxy"
    elif provider == "anthropic":
        client = Anthropic(api_key=api_key)
        backend = "anthropic"
    else:
        client = OpenAI(api_key=api_key)
        backend = "openai"

    return client, backend, model, base_url


# ─────────────────────────────────────────
# 单批次对齐
# ─────────────────────────────────────────

DIMENSIONS = [
    "claim", "mechanism", "evidence", "assumption",
    "boundary", "contrast", "open", "formulation",
]


def empty_cn():
    return {d: [] for d in DIMENSIONS}


def make_empty_alignment(ref: dict, source: str, reasoning: str) -> dict:
    return {
        "ref_id": ref["ref_id"],
        "citation_type": ref["citation_type"],
        "cognitive_nodes": empty_cn(),
        "alignment_reasoning": reasoning,
        "alignment_source": source,
    }

def request_alignment_raw(client, backend: str, model: str, user_content: str) -> str:
    if backend == "anthropic":
        resp = client.messages.create(
            model=model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )
        return resp.content[0].text.strip()

    resp = client.chat.completions.create(
        model=model,
        temperature=0,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    )
    content = resp.choices[0].message.content
    if isinstance(content, list):
        return "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        ).strip()
    return (content or "").strip()


def align_batch(client, backend: str, batch: list, eu_nodes: list,
                model: str, max_retries: int = 3) -> list:
    """对一批 ref 做 LLM 对齐，返回对齐结果列表。"""
    user_content = json.dumps(
        {"eu_nodes": eu_nodes, "refs": batch},
        ensure_ascii=False
    )
    valid_eu_ids = {e["local_id"] for e in eu_nodes}
    batch_ref_map = {r["ref_id"]: r for r in batch}

    for attempt in range(max_retries):
        try:
            raw = request_alignment_raw(client, backend, model, user_content)

            # 清理可能的 markdown 包裹
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            raw = raw.strip()

            parsed = json.loads(raw)
            if not isinstance(parsed, list):
                raise ValueError("LLM output is not a list")

            # 补全缺失字段
            results_map = {}
            for item in parsed:
                if not isinstance(item, dict):
                    continue
                ref_id = item.get("ref_id")
                if ref_id not in batch_ref_map or ref_id in results_map:
                    continue

                cn = item.get("cognitive_nodes", {})
                normalized_cn = empty_cn()
                if isinstance(cn, dict):
                    for dim in DIMENSIONS:
                        nodes = cn.get(dim, [])
                        if not isinstance(nodes, list):
                            continue
                        for n in nodes:
                            if not isinstance(n, dict):
                                continue
                            local_id = n.get("local_id")
                            if local_id not in valid_eu_ids:
                                continue
                            anchor_text = (n.get("anchor_text") or "").strip()
                            try:
                                confidence = float(n.get("confidence", 0.7))
                            except (TypeError, ValueError):
                                confidence = 0.7
                            normalized_cn[dim].append({
                                "local_id": local_id,
                                "anchor_text": anchor_text[:200],
                                "confidence": max(0.0, min(1.0, confidence)),
                            })

                ref = batch_ref_map[ref_id]
                results_map[ref_id] = {
                    "ref_id": ref_id,
                    "citation_type": item.get("citation_type") or ref["citation_type"],
                    "cognitive_nodes": normalized_cn,
                    "alignment_reasoning": item.get("alignment_reasoning", ""),
                    "alignment_source": "llm",
                }

            results = []
            for ref in batch:
                results.append(
                    results_map.get(
                        ref["ref_id"],
                        make_empty_alignment(ref, "llm_missing", "llm_missing_ref"),
                    )
                )

            return results

        except json.JSONDecodeError as e:
            print(f"    JSON parse error (attempt {attempt+1}): {e}")
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)
        except Exception as e:
            print(f"    API error (attempt {attempt+1}): {e}")
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)

    # 全部失败 → 返回空对齐
    print(f"    All retries failed for batch, returning empty alignments")
    return [
        make_empty_alignment(r, "failed", "alignment_failed")
        for r in batch
    ]


# ─────────────────────────────────────────
# 主流程
# ─────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--eu",         required=True)
    parser.add_argument("--graph",      required=True)
    parser.add_argument("--config",     default=None,
                        help="Claude/OpenAI 配置 yaml（支持 model_name, api_key, api_base_url）")
    parser.add_argument("--output",     default="cognitive_nodes_aligned_llm.json")
    parser.add_argument("--batch_size", type=int, default=8,
                        help="每次 API 调用处理的文献数（建议 6-10）")
    parser.add_argument("--model",      default=None,
                        help="可覆盖配置文件中的 model_name")
    parser.add_argument("--delay",      type=float, default=0.8,
                        help="批次间间隔秒数（避免 rate limit）")
    parser.add_argument("--resume",     default=None,
                        help="已有的输出文件，跳过已完成的 ref_id（断点续跑）")
    args = parser.parse_args()

    client, backend, model_name, base_url = build_client_and_model(args)

    print(f"Loading data...")
    paper_id, eu_nodes, refs = load_inputs(args.eu, args.graph)
    print(f"  EU nodes: {len(eu_nodes)}")
    print(f"  Refs:     {len(refs)}")
    print(f"  Model:    {model_name}")
    print(f"  Backend:  {backend}")
    if base_url:
        print(f"  Base URL: {base_url}")
    print(f"  Batch:    {args.batch_size}")
    print()

    # 断点续跑：加载已有结果
    done_ids = set()
    existing_results = []
    if args.resume and Path(args.resume).exists():
        existing = json.loads(Path(args.resume).read_text(encoding="utf-8"))
        existing_results = existing.get("alignments", [])
        done_ids = {a["ref_id"] for a in existing_results}
        print(f"Resuming: {len(done_ids)} refs already done, skipping...")
        print()

    # 过滤掉已完成的
    pending = [r for r in refs if r["ref_id"] not in done_ids]
    print(f"Pending: {len(pending)} refs")
    print()

    # 分批处理
    all_results = list(existing_results)
    batches = [
        pending[i:i+args.batch_size]
        for i in range(0, len(pending), args.batch_size)
    ]

    for bi, batch in enumerate(batches):
        ids = [r["ref_id"] for r in batch]
        print(f"Batch {bi+1}/{len(batches)}: {ids}")

        results = align_batch(client, backend, batch, eu_nodes, model_name)
        all_results.extend(results)

        # 统计命中
        for r in results:
            hits = sum(len(v) for v in r["cognitive_nodes"].values())
            src = r.get("alignment_source","?")
            print(f"  {r['ref_id']:10s} [{r['citation_type']:12s}] "
                  f"hits={hits}  src={src}")

        # 每批完成后立即写盘（防中断丢失）
        out = {
            "paper_id":    paper_id,
            "total_refs":  len(all_results),
            "eu_nodes":    [e["local_id"] for e in eu_nodes],
            "alignments":  all_results,
        }
        Path(args.output).write_text(
            json.dumps(out, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        if bi < len(batches) - 1:
            time.sleep(args.delay)

    # 最终统计
    print()
    print(f"=== 完成 ===")
    print(f"  总对齐数:   {len(all_results)}")

    total_hits = sum(
        sum(len(v) for v in a["cognitive_nodes"].values())
        for a in all_results
    )
    zero_hits = sum(
        1 for a in all_results
        if all(len(v) == 0 for v in a["cognitive_nodes"].values())
    )
    from collections import Counter
    src_counts = Counter(a.get("alignment_source") for a in all_results)

    print(f"  总命中边:   {total_hits}")
    print(f"  零命中 refs:{zero_hits}")
    print(f"  来源分布:   {dict(src_counts)}")
    print(f"  输出文件:   {args.output}")

    # 每个 EU 节点的命中数
    print()
    print("=== EU 节点入度 ===")
    node_hits = Counter()
    for a in all_results:
        for dim, nodes in a["cognitive_nodes"].items():
            for n in nodes:
                node_hits[n["local_id"]] += 1
    for lid, cnt in sorted(node_hits.items(), key=lambda x: -x[1]):
        print(f"  {lid:22s}: {cnt}")


if __name__ == "__main__":
    main()
