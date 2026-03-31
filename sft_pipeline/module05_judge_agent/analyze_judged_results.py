#!/usr/bin/env python3
"""
analyze_judged_results.py
分析 judged_results.json 的输出质量与统计信息。

用法：
    python sft_pipeline/module05_judge_agent/analyze_judged_results.py \
        sft_pipeline/sft/10.1101_2020.05.04.075119/judged_results.json

    # 或指定输出目录保存 JSON 摘要
    python sft_pipeline/module05_judge_agent/analyze_judged_results.py \
        sft_pipeline/sft/10.1101_2020.05.04.075119/judged_results.json \
        --out-dir reports/
"""

import json
import sys
import argparse
import os
from collections import defaultdict, Counter
from typing import Any


# ─────────────────────────────────────────────────────────────────────────────
# 工具函数
# ─────────────────────────────────────────────────────────────────────────────

def load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def pct(num: int, denom: int) -> str:
    if denom == 0:
        return "N/A"
    return f"{num / denom * 100:.1f}%"


def avg(lst: list) -> float:
    return sum(lst) / len(lst) if lst else 0.0


def hr(char: str = "─", width: int = 70) -> str:
    return char * width


# ─────────────────────────────────────────────────────────────────────────────
# 分析函数
# ─────────────────────────────────────────────────────────────────────────────

def analyze(data: dict) -> dict:
    """
    遍历 judged_results.json，收集各维度统计信息。

    核心原则：
    - Core_Must_Find / Optional_Enhance 的命中率统计均基于 **去重后的 ref_id**
      （同一篇引文可能出现在多个 subtask，只要任意一次 found 即算命中）
    - extra_hits 不涉及去重，按条目计数
    """
    meta_stats = data.get("generation_meta", {}).get("stats", {})
    config = data.get("generation_meta", {}).get("config", {})
    judged = data.get("judged_results", [])

    # ── 1. 顶层元信息 ────────────────────────────────────────────────────────
    top_level = {
        "paper_id": data.get("paper_id", "unknown"),
        "schema_version": data.get("schema_version", "unknown"),
        "generated_at": data.get("generated_at", "unknown"),
        "total_seeds": meta_stats.get("total_seeds", 0),
        "total_subtasks": meta_stats.get("total_subtasks", 0),
        "extra_collected": meta_stats.get("extra_hits_collected", 0),
        "extra_abstract_fetched": meta_stats.get("extra_hits_abstract_fetched", 0),
        "abstract_fetch_stats": meta_stats.get("abstract_fetch_stats", {}),
        "config": config,
    }

    # ── 2. 遍历收集 ──────────────────────────────────────────────────────────
    seed_stats = []
    subtask_stats = []

    # 全局去重：ref_id → {label, found, weight, abstract_len}
    global_ref_dedup: dict = {}
    citation_type_counter: Counter = Counter()
    abstract_len_extra: list = []
    extra_source_counter: Counter = Counter()
    subtask_query_counts: list = []
    subtask_result_counts: list = []

    for seed in judged:
        seed_id = seed.get("seed_id", "?")
        seed_subtasks = seed.get("subtasks", [])

        # seed 级去重
        seed_ref_dedup: dict = {}
        seed_extra = 0

        for subtask in seed_subtasks:
            stid = subtask.get("subtask_id", "?")
            refs = subtask.get("ref_judgments", [])
            extras = subtask.get("extra_hits", [])
            queries = subtask.get("queries", [])

            subtask_query_counts.append(len(queries))
            total_results = sum(q.get("result_count", 0) for q in queries)
            subtask_result_counts.append(total_results)

            # subtask 级去重
            st_ref_dedup: dict = {}
            st_opt_found = 0
            st_opt_dropped = 0

            for ref in refs:
                rid = ref.get("ref_id", "?")
                label = ref.get("label", "unknown")
                status = ref.get("match_status", "unknown")
                ctype = ref.get("citation_type", "unknown")
                weight = ref.get("composite_weight", 0.0)
                abstract = ref.get("abstract", "") or ""

                citation_type_counter[ctype] += 1

                # 全局去重
                if rid not in global_ref_dedup:
                    global_ref_dedup[rid] = {
                        "label": label,
                        "found": False,
                        "weight": weight,
                        "abstract_len": len(abstract) if abstract else 0,
                    }
                if status == "found":
                    global_ref_dedup[rid]["found"] = True

                # seed 级去重
                if rid not in seed_ref_dedup:
                    seed_ref_dedup[rid] = {"label": label, "found": False}
                if status == "found":
                    seed_ref_dedup[rid]["found"] = True

                # subtask 级去重
                if rid not in st_ref_dedup:
                    st_ref_dedup[rid] = {"label": label, "found": False}
                if status == "found":
                    st_ref_dedup[rid]["found"] = True

                if label == "Optional_Enhance":
                    if status == "found":
                        st_opt_found += 1
                    else:
                        st_opt_dropped += 1

            # subtask 去重后 Core 统计
            st_core_refs = {rid: v for rid, v in st_ref_dedup.items()
                            if v["label"] == "Core_Must_Find"}
            st_core_total = len(st_core_refs)
            st_core_found = sum(1 for v in st_core_refs.values() if v["found"])

            for hit in extras:
                src = hit.get("abstract_source", "unknown") or "unknown"
                extra_source_counter[src] += 1
                ab = hit.get("abstract", "") or ""
                if ab:
                    abstract_len_extra.append(len(ab))

            seed_extra += len(extras)

            subtask_stats.append({
                "seed_id": seed_id,
                "subtask_id": stid,
                "core_total": st_core_total,
                "core_found": st_core_found,
                "opt_found": st_opt_found,
                "opt_dropped": st_opt_dropped,
                "extra_hits": len(extras),
                "queries": len(queries),
                "total_results": total_results,
            })

        # seed 去重后 Core 统计
        seed_core_refs = {rid: v for rid, v in seed_ref_dedup.items()
                          if v["label"] == "Core_Must_Find"}
        seed_core_total = len(seed_core_refs)
        seed_core_found = sum(1 for v in seed_core_refs.values() if v["found"])

        seed_stats.append({
            "seed_id": seed_id,
            "subtask_count": len(seed_subtasks),
            "core_total": seed_core_total,
            "core_found": seed_core_found,
            "extra_hits": seed_extra,
        })

    # ── 3. 全局去重汇总 ──────────────────────────────────────────────────────
    label_groups: dict = defaultdict(
        lambda: {"total": 0, "found": 0, "weights": [], "abstract_lens": []}
    )
    for rid, info in global_ref_dedup.items():
        lbl = info["label"]
        label_groups[lbl]["total"] += 1
        if info["found"]:
            label_groups[lbl]["found"] += 1
        label_groups[lbl]["weights"].append(info["weight"])
        if info["abstract_len"] > 0:
            label_groups[lbl]["abstract_lens"].append(info["abstract_len"])

    match_status_by_label: dict = {}
    avg_weight_by_label: dict = {}
    for lbl, g in label_groups.items():
        match_status_by_label[lbl] = {
            "found": g["found"],
            "missing": g["total"] - g["found"],
            "total": g["total"],
        }
        avg_weight_by_label[lbl] = avg(g["weights"])

    core_g = label_groups.get("Core_Must_Find", {})
    abstract_len_core = core_g.get("abstract_lens", [])
    core_total_dedup = match_status_by_label.get(
        "Core_Must_Find", {}).get("total", 0)
    core_found_dedup = match_status_by_label.get(
        "Core_Must_Find", {}).get("found", 0)
    core_missing_dedup = match_status_by_label.get(
        "Core_Must_Find", {}).get("missing", 0)

    opt_g = label_groups.get("Optional_Enhance", {})
    opt_total_dedup = opt_g.get("total", 0)
    opt_found_dedup = opt_g.get("found", 0)

    # 写回 top_level（去重后的权威数字）
    top_level.update({
        "core_total_dedup": core_total_dedup,
        "core_found_dedup": core_found_dedup,
        "core_missing_dedup": core_missing_dedup,
        "opt_total_dedup": opt_total_dedup,
        "opt_found_dedup": opt_found_dedup,
        "opt_dropped_dedup": opt_total_dedup - opt_found_dedup,
    })

    return {
        "top_level": top_level,
        "seed_stats": seed_stats,
        "subtask_stats": subtask_stats,
        "citation_type_distribution": dict(citation_type_counter),
        "match_status_by_label": match_status_by_label,
        "avg_weight_by_label": avg_weight_by_label,
        "abstract_coverage": {
            "core_with_abstract": len(abstract_len_core),
            "core_total_dedup": core_total_dedup,
            "core_avg_abstract_len": avg(abstract_len_core),
            "extra_with_abstract": len(abstract_len_extra),
            "extra_total": top_level["extra_collected"],
            "extra_avg_abstract_len": avg(abstract_len_extra),
        },
        "extra_hits_source_distribution": dict(extra_source_counter),
        "subtask_query_stats": {
            "avg_queries_per_subtask": avg(subtask_query_counts),
            "avg_results_per_subtask": avg(subtask_result_counts),
            "max_results_per_subtask": max(subtask_result_counts) if subtask_result_counts else 0,
            "min_results_per_subtask": min(subtask_result_counts) if subtask_result_counts else 0,
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# 报告打印
# ─────────────────────────────────────────────────────────────────────────────

def print_report(r: dict) -> None:
    tl = r["top_level"]
    ac = r["abstract_coverage"]
    sq = r["subtask_query_stats"]

    print(hr("═"))
    print(f"  judged_results.json 分析报告")
    print(f"  paper_id : {tl['paper_id']}")
    print(f"  生成时间 : {tl['generated_at']}")
    print(f"  schema   : {tl['schema_version']}")
    print(hr("═"))

    # ── 1. 整体统计（去重后） ─────────────────────────────────────────────────
    print("\n【1】整体统计（引文去重后）")
    print(hr())
    print(f"  Seeds 数量                  : {tl['total_seeds']}")
    print(f"  Subtasks 数量               : {tl['total_subtasks']}")
    print()
    ct = tl['core_total_dedup']
    cf = tl['core_found_dedup']
    cm = tl['core_missing_dedup']
    print(f"  Core_Must_Find 唯一引文数   : {ct}")
    print(f"    ✔ found（至少一次命中）   : {cf}  ({pct(cf, ct)})")
    print(f"    ✘ missing（全部未命中）   : {cm}  ({pct(cm, ct)})")
    print()
    ot = tl['opt_total_dedup']
    of_ = tl['opt_found_dedup']
    od = tl['opt_dropped_dedup']
    print(f"  Optional_Enhance 唯一引文数 : {ot}")
    print(f"    ✔ found                   : {of_}  ({pct(of_, ot)})")
    print(f"    ✘ dropped                 : {od}  ({pct(od, ot)})")
    print()
    print(f"  Extra Hits 收集             : {tl['extra_collected']}")
    print(f"  Extra Hits 已获 abstract    : {tl['extra_abstract_fetched']}  "
          f"({pct(tl['extra_abstract_fetched'], tl['extra_collected'])})")

    # ── 2. Abstract 召回来源分布 ──────────────────────────────────────────────
    print("\n【2】Abstract 召回来源分布（generation_meta）")
    print(hr())
    fetch_stats = tl.get("abstract_fetch_stats", {})
    total_fetch = sum(fetch_stats.values())
    for src, cnt in sorted(fetch_stats.items(), key=lambda x: -x[1]):
        bar = "█" * int(cnt / max(total_fetch, 1) * 30)
        print(f"  {src:<12}: {cnt:>4}  {pct(cnt, total_fetch):>6}  {bar}")

    # ── 3. Abstract 覆盖率与平均长度 ─────────────────────────────────────────
    print("\n【3】Abstract 覆盖率与平均长度")
    print(hr())
    print(f"  Core_Must_Find  有 abstract : {ac['core_with_abstract']} / {ac['core_total_dedup']}  "
          f"({pct(ac['core_with_abstract'], ac['core_total_dedup'])})")
    print(f"  Core_Must_Find  平均长度    : {ac['core_avg_abstract_len']:.0f} 字符")
    print(f"  Extra Hits      有 abstract : {ac['extra_with_abstract']} / {ac['extra_total']}  "
          f"({pct(ac['extra_with_abstract'], ac['extra_total'])})")
    print(f"  Extra Hits      平均长度    : {ac['extra_avg_abstract_len']:.0f} 字符")

    # ── 4. 引用类型分布 ───────────────────────────────────────────────────────
    print("\n【4】引用类型分布（citation_type，含重复出现）")
    print(hr())
    ct_dist = r["citation_type_distribution"]
    total_ct = sum(ct_dist.values())
    for ctype, cnt in sorted(ct_dist.items(), key=lambda x: -x[1]):
        bar = "█" * int(cnt / max(total_ct, 1) * 30)
        print(f"  {ctype:<20}: {cnt:>4}  {pct(cnt, total_ct):>6}  {bar}")

    # ── 5. 各 label 命中率（去重） ────────────────────────────────────────────
    print("\n【5】各 label 命中率（去重后唯一引文）")
    print(hr())
    for label, status_cnt in sorted(r["match_status_by_label"].items()):
        found = status_cnt.get("found", 0)
        missing = status_cnt.get("missing", 0)
        total = status_cnt.get("total", 0)
        aw = r["avg_weight_by_label"].get(label, 0.0)
        print(f"  {label}")
        print(f"    唯一引文={total}, found={found}, missing={missing}, "
              f"命中率={pct(found, total)}, avg_weight={aw:.4f}")

    # ── 6. Extra Hits abstract 来源分布 ──────────────────────────────────────
    print("\n【6】Extra Hits abstract 来源分布（实际条目）")
    print(hr())
    es = r["extra_hits_source_distribution"]
    total_es = sum(es.values())
    for src, cnt in sorted(es.items(), key=lambda x: -x[1]):
        bar = "█" * int(cnt / max(total_es, 1) * 30)
        print(f"  {src:<12}: {cnt:>4}  {pct(cnt, total_es):>6}  {bar}")

    # ── 7. Subtask 查询统计 ───────────────────────────────────────────────────
    print("\n【7】Subtask 查询统计")
    print(hr())
    print(f"  平均每 subtask 查询数   : {sq['avg_queries_per_subtask']:.2f}")
    print(f"  平均每 subtask 结果数   : {sq['avg_results_per_subtask']:.2f}")
    print(f"  最多结果数（单 subtask）: {sq['max_results_per_subtask']}")
    print(f"  最少结果数（单 subtask）: {sq['min_results_per_subtask']}")

    # ── 8. 逐 Seed 汇总（去重） ───────────────────────────────────────────────
    print("\n【8】逐 Seed 汇总（Core 引文去重后）")
    print(hr())
    print(f"  {'seed_id':<20} {'subtasks':>8} {'core(去重)':>10} "
          f"{'found':>6} {'命中率':>8} {'extra_hits':>10}")
    print(f"  {'-'*20} {'-'*8} {'-'*10} {'-'*6} {'-'*8} {'-'*10}")
    for s in r["seed_stats"]:
        print(f"  {s['seed_id']:<20} {s['subtask_count']:>8} {s['core_total']:>10} "
              f"{s['core_found']:>6} {pct(s['core_found'], s['core_total']):>8} "
              f"{s['extra_hits']:>10}")

    # ── 9. Core 缺失最多的 Top-10 Subtasks（subtask 内去重） ─────────────────
    print("\n【9】Core_Must_Find 缺失最多的 Top-10 Subtasks（subtask 内去重）")
    print(hr())
    worst = sorted(r["subtask_stats"],
                   key=lambda x: x["core_total"] - x["core_found"],
                   reverse=True)[:10]
    print(
        f"  {'subtask_id':<30} {'core(去重)':>10} {'found':>6} {'missing':>8} {'命中率':>8}")
    print(f"  {'-'*30} {'-'*10} {'-'*6} {'-'*8} {'-'*8}")
    for s in worst:
        missing = s["core_total"] - s["core_found"]
        print(f"  {s['subtask_id']:<30} {s['core_total']:>10} {s['core_found']:>6} "
              f"{missing:>8} {pct(s['core_found'], s['core_total']):>8}")

    # ── 10. 配置回显 ──────────────────────────────────────────────────────────
    print("\n【10】运行配置")
    print(hr())
    cfg = tl.get("config", {})
    for k, v in cfg.items():
        print(f"  {k:<35}: {v}")

    print("\n" + hr("═"))
    print("  分析完成")
    print(hr("═"))


# ─────────────────────────────────────────────────────────────────────────────
# 保存 JSON 报告
# ─────────────────────────────────────────────────────────────────────────────

def save_json_report(summary: dict, out_path: str) -> None:
    compact = {k: v for k, v in summary.items() if k != "subtask_stats"}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(compact, f, ensure_ascii=False, indent=2)
    print(f"\n  JSON 报告已保存至: {out_path}")


# ─────────────────────────────────────────────────────────────────────────────
# 主入口
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="分析 judged_results.json 输出质量"
    )
    parser.add_argument("input", help="judged_results.json 文件路径")
    parser.add_argument(
        "--out-dir",
        default=None,
        help="若指定，将 JSON 摘要报告保存到该目录（可选）",
    )
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"[ERROR] 文件不存在: {args.input}", file=sys.stderr)
        sys.exit(1)

    data = load_json(args.input)
    summary = analyze(data)
    print_report(summary)

    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
        paper_id = summary["top_level"]["paper_id"].replace("/", "_")
        out_path = os.path.join(args.out_dir, f"{paper_id}_analysis.json")
        save_json_report(summary, out_path)


if __name__ == "__main__":
    main()
