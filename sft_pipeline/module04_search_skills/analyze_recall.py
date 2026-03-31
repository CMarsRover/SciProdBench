"""
分析 search_results.json 对 enriched_bundle.json 中引用的召回率。

召回定义：
  search_results 中每条 entry 的 ref_ids 是"目标要找到的引用"。
  若该 entry 的任意 hit（title/url/snippet）中包含该引用的 DOI 或 title 关键词，
  则视为该引用被"召回"。

分析维度：
  1. 总体召回率（Core_Must_Find / Optional_Enhance / 未覆盖）
  2. 按 subtask_id 分组的召回情况

用法：
  python sft_pipeline/module04_search_skills/analyze_recall.py
"""

import json
import re
import sys
from pathlib import Path
from collections import defaultdict

# ── 路径 ──────────────────────────────────────────────────────────────────────
BASE = Path("sft_pipeline/sft/10.1101_2020.05.04.075119")
ENRICHED_PATH = BASE / "enriched_bundle.json"
SEARCH_PATH = BASE / "search_results.json"

# ── 匹配参数 ──────────────────────────────────────────────────────────────────
STOPWORDS = {
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "and", "or",
    "by", "with", "from", "is", "are", "was", "were", "be", "been",
    "its", "it", "as", "that", "this", "these", "those", "via", "into",
    "during", "after", "before", "between", "through", "but", "not",
}
TITLE_POOL = 10   # 取 title 前 N 个有效词
TITLE_MIN = 8   # 至少命中其中 M 个词视为匹配


# ─────────────────────────────────────────────────────────────────────────────
# 工具函数
# ─────────────────────────────────────────────────────────────────────────────

def normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    doi = doi.lower().strip()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)
    return doi


def title_keywords(title: str | None) -> list[str]:
    if not title:
        return []
    words = re.findall(r"[a-z0-9]+", title.lower())
    kws = [w for w in words if w not in STOPWORDS and len(w) > 2]
    return kws[:TITLE_POOL]


def hit_text(hit: dict) -> str:
    return " ".join([
        hit.get("url", ""),
        hit.get("title", ""),
        hit.get("snippet", ""),
    ]).lower()


def match_ref_in_hits(ref: dict, hits: list[dict]) -> tuple[bool, str]:
    """
    判断 ref 是否出现在 hits 中。
    返回 (matched, method)，method: "doi" | "title" | "none"
    """
    doi = normalize_doi(ref.get("doi"))
    kws = title_keywords(ref.get("title"))

    for hit in hits:
        text = hit_text(hit)
        if doi and doi in text:
            return True, "doi"
        if kws:
            matched_count = sum(1 for kw in kws if kw in text)
            if matched_count >= TITLE_MIN:
                return True, "title"
    return False, "none"


# ─────────────────────────────────────────────────────────────────────────────
# 加载数据
# ─────────────────────────────────────────────────────────────────────────────

def load_data(enriched_path: Path, search_path: Path):
    with open(enriched_path, encoding="utf-8") as f:
        enriched = json.load(f)
    with open(search_path, encoding="utf-8") as f:
        search = json.load(f)

    # ref_id -> ref 信息
    ref_map: dict[str, dict] = {r["ref_id"]                                : r for r in enriched.get("references", [])}

    # search_results 列表
    entries: list[dict] = search.get("search_results", [])

    return ref_map, entries


# ─────────────────────────────────────────────────────────────────────────────
# 核心：对每个 entry，判断其 ref_ids 中哪些被召回
# ─────────────────────────────────────────────────────────────────────────────

def compute_recall_per_entry(entries: list[dict], ref_map: dict[str, dict]) -> list[dict]:
    """
    返回每个 entry 的召回结果列表，每条包含：
      subtask_id, seed_id, query_id, query_text,
      ref_id, label, weight, recalled, method
    """
    records = []
    for entry in entries:
        hits = entry.get("results", [])
        subtask_id = entry.get("subtask_id", "?")
        seed_id = entry.get("seed_id", "?")
        query_id = entry.get("query_id", "?")
        query_text = entry.get("query_text", "")

        for ref_id in entry.get("ref_ids", []):
            ref = ref_map.get(ref_id)
            if ref is None:
                continue
            recalled, method = match_ref_in_hits(ref, hits)
            records.append({
                "subtask_id": subtask_id,
                "seed_id":    seed_id,
                "query_id":   query_id,
                "query_text": query_text,
                "ref_id":     ref_id,
                "label":      ref.get("label", "unlabeled") or "unlabeled",
                "weight":     ref.get("composite_weight", 0.0),
                "recalled":   recalled,
                "method":     method,
            })
    return records


# ─────────────────────────────────────────────────────────────────────────────
# 汇总：每个 ref 只要被任意一个 query 召回，就算召回
# ─────────────────────────────────────────────────────────────────────────────

def aggregate_by_ref(records: list[dict]) -> dict[str, dict]:
    """
    按 ref_id 聚合：只要有任意一条 record 召回，该 ref 就算召回。
    返回 {ref_id: {label, weight, recalled, method, n_queries}}
    """
    agg: dict[str, dict] = {}
    for rec in records:
        rid = rec["ref_id"]
        if rid not in agg:
            agg[rid] = {
                "ref_id":    rid,
                "label":     rec["label"],
                "weight":    rec["weight"],
                "recalled":  False,
                "method":    "none",
                "n_queries": 0,
            }
        agg[rid]["n_queries"] += 1
        if rec["recalled"] and not agg[rid]["recalled"]:
            agg[rid]["recalled"] = True
            agg[rid]["method"] = rec["method"]
    return agg


def aggregate_by_subtask(records: list[dict]) -> dict[str, dict]:
    """
    按 subtask_id 聚合：每个 subtask 下，其 ref_ids 中有多少被召回。
    同一 subtask 下同一 ref_id 只要有任意 query 召回即算。
    """
    # subtask -> ref_id -> recalled
    subtask_ref: dict[str, dict[str, bool]] = defaultdict(dict)
    subtask_meta: dict[str, dict] = {}

    for rec in records:
        sid = rec["subtask_id"]
        rid = rec["ref_id"]
        if sid not in subtask_meta:
            subtask_meta[sid] = {"seed_id": rec["seed_id"]}
        if rid not in subtask_ref[sid]:
            subtask_ref[sid][rid] = False
        if rec["recalled"]:
            subtask_ref[sid][rid] = True

    result = {}
    for sid, ref_dict in subtask_ref.items():
        n_total = len(ref_dict)
        n_recalled = sum(1 for v in ref_dict.values() if v)
        result[sid] = {
            "seed_id":    subtask_meta[sid]["seed_id"],
            "n_refs":     n_total,
            "n_recalled": n_recalled,
            "recall_rate": n_recalled / n_total if n_total else 0.0,
            "ref_status": ref_dict,
        }
    return result


# ─────────────────────────────────────────────────────────────────────────────
# 打印报告
# ─────────────────────────────────────────────────────────────────────────────

def print_overall(ref_map: dict, agg_by_ref: dict[str, dict], entries: list[dict]):
    """总体召回率报告（按 label 分组）"""

    # 找出完全未被任何 query 覆盖的 ref（不在 search_results 的 ref_ids 中）
    covered_ref_ids = set(agg_by_ref.keys())
    all_ref_ids = set(ref_map.keys())
    uncovered_ids = all_ref_ids - covered_ref_ids

    print("=" * 70)
    print("【总体召回率分析】")
    print(f"  enriched_bundle 总引用数 : {len(all_ref_ids)}")
    print(f"  被查询覆盖的引用数       : {len(covered_ref_ids)}")
    print(f"  未被任何查询覆盖         : {len(uncovered_ids)}")
    print("=" * 70)

    for label in ["Core_Must_Find", "Optional_Enhance"]:
        group = [v for v in agg_by_ref.values() if v["label"] == label]
        # 加上未覆盖的同 label ref
        uncov_group = [ref_map[rid] for rid in uncovered_ids
                       if (ref_map[rid].get("label") or "unlabeled") == label]

        n_total = len(group) + len(uncov_group)
        n_recalled = sum(1 for v in group if v["recalled"])
        n_doi = sum(1 for v in group if v["method"] == "doi")
        n_title = sum(1 for v in group if v["method"] == "title")
        n_uncov = len(uncov_group)
        rate = n_recalled / n_total * 100 if n_total else 0

        print(f"\n{'─'*70}")
        print(f"  [{label}]  总计 {n_total} 条")
        print(f"{'─'*70}")
        print(f"  召回数      : {n_recalled} / {n_total}  ({rate:.1f}%)")
        print(f"  DOI 匹配    : {n_doi}")
        print(f"  Title 匹配  : {n_title}")
        print(f"  未被查询覆盖 : {n_uncov}  (Module 03 未为其生成查询)")

        # 未召回（含未覆盖）
        missed_covered = [
            {"ref_id": v["ref_id"], "weight": v["weight"], "method": v["method"],
             "title": (ref_map.get(v["ref_id"], {}).get("title") or "")[:65]}
            for v in group if not v["recalled"]
        ]
        missed_all = missed_covered + [
            {"ref_id": r["ref_id"], "weight": r.get("composite_weight", 0),
             "method": "no_query",
             "title": (r.get("title") or "")[:65]}
            for r in uncov_group
        ]
        if missed_all:
            print(f"\n  ▼ 未召回 {len(missed_all)} 条（按权重降序）：")
            print(f"  {'ref_id':<10} {'weight':>7}  {'原因':<10}  title")
            print(f"  {'-'*10} {'-'*7}  {'-'*10}  {'-'*45}")
            for r in sorted(missed_all, key=lambda x: -x.get("weight", 0)):
                reason = r.get("method", "none")
                title = r.get("title", "")
                print(
                    f"  {r['ref_id']:<10} {r.get('weight',0):>7.4f}  {reason:<10}  {title}")


def print_subtask(agg_by_subtask: dict[str, dict], ref_map: dict):
    """按 subtask 分组的召回情况"""
    print(f"\n{'='*70}")
    print("【按 Subtask 召回情况】")
    print(f"{'='*70}")
    print(f"  {'subtask_id':<25} {'seed':<12} {'refs':>6} {'召回':>6} {'召回率':>8}")
    print(f"  {'-'*25} {'-'*12} {'-'*6} {'-'*6} {'-'*8}")

    for sid in sorted(agg_by_subtask.keys()):
        info = agg_by_subtask[sid]
        rate = info["recall_rate"] * 100
        bar = "█" * int(rate / 10)
        print(f"  {sid:<25} {info['seed_id']:<12} {info['n_refs']:>6} "
              f"{info['n_recalled']:>6} {rate:>7.1f}%  {bar}")

    # 按 seed 汇总
    seed_agg: dict[str, dict] = defaultdict(
        lambda: {"n_refs": 0, "n_recalled": 0})
    for sid, info in agg_by_subtask.items():
        seed = info["seed_id"]
        seed_agg[seed]["n_refs"] += info["n_refs"]
        seed_agg[seed]["n_recalled"] += info["n_recalled"]

    print(f"\n  {'─'*70}")
    print(f"  按 Seed 汇总（同一 ref 在多个 subtask 中重复计算）：")
    print(f"  {'seed_id':<15} {'refs':>6} {'召回':>6} {'召回率':>8}")
    for seed in sorted(seed_agg.keys()):
        s = seed_agg[seed]
        rate = s["n_recalled"] / s["n_refs"] * 100 if s["n_refs"] else 0
        print(
            f"  {seed:<15} {s['n_refs']:>6} {s['n_recalled']:>6} {rate:>7.1f}%")


# ─────────────────────────────────────────────────────────────────────────────
# 主入口
# ─────────────────────────────────────────────────────────────────────────────

def main():
    enriched_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ENRICHED_PATH
    search_path = Path(sys.argv[2]) if len(sys.argv) > 2 else SEARCH_PATH

    ref_map, entries = load_data(enriched_path, search_path)

    # 逐条计算召回
    records = compute_recall_per_entry(entries, ref_map)

    # 聚合
    agg_by_ref = aggregate_by_ref(records)
    agg_by_subtask = aggregate_by_subtask(records)

    # 打印
    print_overall(ref_map, agg_by_ref, entries)
    print_subtask(agg_by_subtask, ref_map)

    # 总体汇总行
    total = len(ref_map)
    recalled_total = sum(1 for v in agg_by_ref.values() if v["recalled"])
    print(f"\n{'='*70}")
    print(f"  全局总体召回率（去重）：{recalled_total} / {total}  "
          f"({recalled_total/total*100:.1f}%)")
    print(f"  匹配参数：title 取前 {TITLE_POOL} 个有效词，至少命中 {TITLE_MIN} 个")
    print("=" * 70)


if __name__ == "__main__":
    main()
