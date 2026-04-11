"""
分析 search_results.json 的搜索效果
用法：python sft_pipeline/module04_search_skills/analyze_search_results.py
"""

import json
import sys
from pathlib import Path
from collections import Counter, defaultdict
from urllib.parse import urlparse


SEARCH_RESULTS_PATH = Path(
    "sft_pipeline/sft/10.1101_2020.05.04.075119/search_results.json")


def load_results(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ─────────────────────────────────────────────
# 1. 基本统计
# ─────────────────────────────────────────────
def section_basic_stats(data: dict):
    meta = data["generation_meta"]
    stats = meta["stats"]
    cfg = meta["search_config"]

    print("=" * 60)
    print("【1】基本统计")
    print("=" * 60)
    print(f"  paper_id            : {data['paper_id']}")
    print(f"  generated_at        : {data['generated_at']}")
    print(f"  provider            : {cfg['provider']}")
    print(f"  top_k               : {cfg['top_k']}")
    print(f"  total_queries       : {stats['total_queries_executed']}")
    print(f"  total_results       : {stats['total_results_collected']}")
    print(f"  failed_queries      : {stats['failed_queries']}")
    print(f"  avg_results/query   : {stats['avg_results_per_query']:.2f}")
    print()


# ─────────────────────────────────────────────
# 2. 查询类型分布
# ─────────────────────────────────────────────
def section_query_type_dist(results: list[dict]):
    type_counter: Counter = Counter()
    type_result_count: defaultdict = defaultdict(int)

    for r in results:
        qt = r.get("query_type", "unknown")
        type_counter[qt] += 1
        type_result_count[qt] += len(r.get("results", []))

    print("=" * 60)
    print("【2】查询类型分布")
    print("=" * 60)
    print(f"  {'类型':<15} {'查询数':>8} {'结果总数':>10} {'平均结果数':>12}")
    print(f"  {'-'*15} {'-'*8} {'-'*10} {'-'*12}")
    for qt, cnt in type_counter.most_common():
        avg = type_result_count[qt] / cnt if cnt else 0
        print(f"  {qt:<15} {cnt:>8} {type_result_count[qt]:>10} {avg:>12.2f}")
    print()


# ─────────────────────────────────────────────
# 3. 成功 / 失败分布
# ─────────────────────────────────────────────
def section_status_dist(results: list[dict]):
    status_counter: Counter = Counter(
        r.get("search_status", "unknown") for r in results)

    print("=" * 60)
    print("【3】搜索状态分布")
    print("=" * 60)
    total = len(results)
    for status, cnt in status_counter.most_common():
        pct = cnt / total * 100 if total else 0
        print(f"  {status:<12} : {cnt:>5}  ({pct:.1f}%)")
    print()


# ─────────────────────────────────────────────
# 4. 每条查询结果数量分布
# ─────────────────────────────────────────────
def section_result_count_dist(results: list[dict]):
    counts = [len(r.get("results", [])) for r in results]
    if not counts:
        return

    from statistics import mean, median, stdev
    bucket: Counter = Counter()
    for c in counts:
        if c == 0:
            bucket["0"] += 1
        elif c <= 3:
            bucket["1-3"] += 1
        elif c <= 5:
            bucket["4-5"] += 1
        elif c <= 8:
            bucket["6-8"] += 1
        else:
            bucket["9-10"] += 1

    print("=" * 60)
    print("【4】每条查询返回结果数分布")
    print("=" * 60)
    print(f"  均值={mean(counts):.2f}  中位数={median(counts):.1f}  "
          f"标准差={stdev(counts) if len(counts) > 1 else 0:.2f}  "
          f"最小={min(counts)}  最大={max(counts)}")
    print()
    for label in ["0", "1-3", "4-5", "6-8", "9-10"]:
        cnt = bucket.get(label, 0)
        bar = "█" * (cnt * 30 // len(counts)) if counts else ""
        print(f"  [{label:>5}] {cnt:>4}  {bar}")
    print()


# ─────────────────────────────────────────────
# 5. 来源域名 Top-15
# ─────────────────────────────────────────────
def section_top_sources(results: list[dict]):
    source_counter: Counter = Counter()
    for r in results:
        for hit in r.get("results", []):
            src = hit.get("source") or urlparse(hit.get("url", "")).netloc
            if src:
                source_counter[src] += 1

    print("=" * 60)
    print("【5】来源域名 Top-15")
    print("=" * 60)
    total_hits = sum(source_counter.values())
    for src, cnt in source_counter.most_common(15):
        pct = cnt / total_hits * 100 if total_hits else 0
        bar = "█" * int(pct / 2)
        print(f"  {src:<40} {cnt:>5}  ({pct:5.1f}%)  {bar}")
    print()


# ─────────────────────────────────────────────
# 6. Seed 覆盖情况
# ─────────────────────────────────────────────
def section_seed_coverage(results: list[dict]):
    seed_query_count: defaultdict = defaultdict(int)
    seed_result_count: defaultdict = defaultdict(int)
    seed_ref_ids: defaultdict = defaultdict(set)

    for r in results:
        sid = r.get("seed_id", "unknown")
        seed_query_count[sid] += 1
        seed_result_count[sid] += len(r.get("results", []))
        for ref in r.get("ref_ids", []):
            seed_ref_ids[sid].add(ref)

    print("=" * 60)
    print("【6】Seed 覆盖情况（前 10 个）")
    print("=" * 60)
    print(f"  {'seed_id':<20} {'查询数':>8} {'结果总数':>10} {'关联ref数':>10}")
    print(f"  {'-'*20} {'-'*8} {'-'*10} {'-'*10}")
    for sid in sorted(seed_query_count)[:10]:
        print(f"  {sid:<20} {seed_query_count[sid]:>8} "
              f"{seed_result_count[sid]:>10} {len(seed_ref_ids[sid]):>10}")
    total_seeds = len(seed_query_count)
    print(f"\n  共 {total_seeds} 个 seed，"
          f"总关联 ref 数（去重）= {len(set().union(*seed_ref_ids.values()))}")
    print()


# ─────────────────────────────────────────────
# 7. 典型查询示例（每种类型各取 1 条）
# ─────────────────────────────────────────────
def section_sample_queries(results: list[dict]):
    seen_types: set = set()
    samples: list[dict] = []
    for r in results:
        qt = r.get("query_type", "unknown")
        if qt not in seen_types and r.get("search_status") == "success":
            seen_types.add(qt)
            samples.append(r)

    print("=" * 60)
    print("【7】典型查询示例（每种类型各 1 条）")
    print("=" * 60)
    for r in samples:
        print(f"\n  ▶ [{r['query_type']}]  {r['query_id']}")
        print(
            f"    query : {r['query_text'][:90]}{'...' if len(r['query_text']) > 90 else ''}")
        print(
            f"    refs  : {r['ref_ids'][:5]}{'...' if len(r['ref_ids']) > 5 else ''}")
        hits = r.get("results", [])
        if hits:
            h = hits[0]
            print(f"    top-1 : [{h['rank']}] {h['title'][:70]}")
            print(f"            {h['url']}")
    print()


# ─────────────────────────────────────────────
# 主入口
# ─────────────────────────────────────────────
def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else SEARCH_RESULTS_PATH
    if not path.exists():
        print(f"[ERROR] 文件不存在: {path}")
        sys.exit(1)

    data = load_results(path)
    results: list[dict] = data.get("search_results", [])

    section_basic_stats(data)
    section_query_type_dist(results)
    section_status_dist(results)
    section_result_count_dist(results)
    section_top_sources(results)
    section_seed_coverage(results)
    section_sample_queries(results)

    print("=" * 60)
    print("分析完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
