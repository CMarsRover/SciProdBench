#!/usr/bin/env python3
"""
analyze_output_stats.py
─────────────────────────────────────────────────────────────────────────────
扫描 ResearchFish/output_graphs 下所有已处理的论文，汇总宏观统计信息：
 - 总文章数 / V1完成 / V2完成
 - 摘要覆盖率（按来源分类）
 - DOI 覆盖率
 - 引用类型分布
 - 异常情况（ANOMALY 行）
 - 逐文章明细表

用法:
    python analyze_output_stats.py
    python analyze_output_stats.py --output_dir path/to/output_graphs
    python analyze_output_stats.py --sort abstract_rate   # 按摘要率升序排列
"""

import json
import sys
import argparse
from pathlib import Path
from collections import defaultdict

# ──────────────────────────────────────────────────────────────────────────────
# 配置
# ──────────────────────────────────────────────────────────────────────────────
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output_graphs"

ABSTRACT_SOURCES = ["prefilled_json", "s2", "claude_search", "openalex", "llm", "none"]
CITATION_TYPES   = ["supportive", "contrastive", "derivative", "unknown"]


# ──────────────────────────────────────────────────────────────────────────────
# 分析单篇
# ──────────────────────────────────────────────────────────────────────────────

def analyze_paper_dir(paper_dir: Path) -> dict:
    """分析单个论文目录，返回统计 dict。"""
    result = {
        "paper_id":    paper_dir.name,
        "v1_done":     False,
        "v2_done":     False,
        "v1_refs_total":       0,
        "v1_refs_resolved":    0,
        "v1_abstract_total":   0,
        "v1_abstract_backfill_sources": {},
        "v1_doi_total":        0,
        "v1_doi_backfill":     {},
        "v2_refs_total":       0,
        "v2_refs_processed":   0,
        "v2_abstract_sources": {},
        "v2_abstract_found":   0,
        "v2_doi_found":        0,
        "v2_doi_total":        0,
        "v2_citation_types":   {},
        "anomalies":           [],
        "anchor_title":        "",
    }

    # ── V1 JSON ───────────────────────────────────────────────────────────────
    v1_files = sorted(paper_dir.glob("*_v1_graph.json"))
    if v1_files:
        try:
            with open(v1_files[-1], encoding="utf-8") as f:
                v1 = json.load(f)
            result["v1_done"] = True
            anchor = v1.get("anchor", {})
            result["anchor_title"] = anchor.get("title", "")[:80]

            refs = v1.get("references", [])
            result["v1_refs_total"] = len(refs)
            result["v1_refs_resolved"] = sum(
                1 for r in refs
                if not (r.get("paper", {}).get("paper_id", "").startswith("ref_"))
            )

            # 摘要 & DOI 统计
            abs_sources = defaultdict(int)
            doi_found = 0
            for r in refs:
                p = r.get("paper", {})
                src = p.get("abstract_source") or "none"
                abs_sources[src] += 1
                if p.get("doi"):
                    doi_found += 1
            result["v1_abstract_total"] = sum(
                v for k, v in abs_sources.items() if k != "none"
            )
            result["v1_abstract_backfill_sources"] = dict(abs_sources)
            result["v1_doi_total"] = doi_found

            # 从 meta 读 doi_backfill
            meta = v1.get("meta", {})
            result["v1_doi_backfill"] = meta.get("doi_backfill", {})

        except Exception as e:
            result["v1_error"] = str(e)

    # ── V2 JSON ───────────────────────────────────────────────────────────────
    v2_files = sorted(paper_dir.glob("*_v2_graph*.json"))
    if v2_files:
        try:
            with open(v2_files[-1], encoding="utf-8") as f:
                v2 = json.load(f)
            result["v2_done"] = True
            if not result["anchor_title"]:
                result["anchor_title"] = v2.get("anchor", {}).get("title", "")[:80]

            refs = v2.get("references", [])
            result["v2_refs_total"]     = len(refs)
            result["v2_refs_processed"] = len(refs)

            abs_sources = defaultdict(int)
            doi_found = 0
            ctype_dist = defaultdict(int)
            for r in refs:
                p = r.get("paper", {})
                src = p.get("abstract_source") or "none"
                abs_sources[src] += 1
                if p.get("doi"):
                    doi_found += 1
                ct = p.get("citation_type") or "unknown"
                ctype_dist[ct] += 1

            result["v2_abstract_sources"] = dict(abs_sources)
            result["v2_abstract_found"]   = sum(
                v for k, v in abs_sources.items() if k != "none"
            )
            result["v2_doi_found"]  = doi_found
            result["v2_doi_total"]  = len(refs)
            result["v2_citation_types"] = dict(ctype_dist)

        except Exception as e:
            result["v2_error"] = str(e)

    # ── worker.log: 提取 ANOMALY 行 ───────────────────────────────────────────
    log_file = paper_dir / "worker.log"
    if log_file.exists():
        try:
            with open(log_file, encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if "[ANOMALY]" in line:
                        result["anomalies"].append(line)
        except Exception:
            pass

    return result


# ──────────────────────────────────────────────────────────────────────────────
# 打印函数
# ──────────────────────────────────────────────────────────────────────────────

def bar(ratio: float, width: int = 20) -> str:
    filled = int(ratio * width)
    return "█" * filled + "░" * (width - filled)

def fmt_pct(num, den) -> str:
    if den == 0:
        return " N/A "
    return f"{num/den*100:5.1f}%"

def print_summary(papers: list[dict]):
    total      = len(papers)
    v1_done    = sum(1 for p in papers if p["v1_done"])
    v2_done    = sum(1 for p in papers if p["v2_done"])
    both_done  = sum(1 for p in papers if p["v1_done"] and p["v2_done"])

    # 全局 V2 摘要 & DOI 聚合（以 V2 为准，V2 没有的回退到 V1）
    total_refs      = 0
    total_abs_found = 0
    total_doi_found = 0
    abs_src_agg     = defaultdict(int)
    ctype_agg       = defaultdict(int)
    anomaly_papers  = []

    for p in papers:
        if p["v2_done"]:
            n   = p["v2_refs_total"]
            af  = p["v2_abstract_found"]
            df  = p["v2_doi_found"]
            for k, v in p["v2_abstract_sources"].items():
                abs_src_agg[k] += v
            for k, v in p["v2_citation_types"].items():
                ctype_agg[k] += v
        elif p["v1_done"]:
            n   = p["v1_refs_total"]
            af  = p["v1_abstract_total"]
            df  = p["v1_doi_total"]
        else:
            continue
        total_refs      += n
        total_abs_found += af
        total_doi_found += df
        if p["anomalies"]:
            anomaly_papers.append(p)

    print()
    print("═" * 72)
    print("  ResearchFish · Output Statistics")
    print("═" * 72)
    print(f"  论文目录总数   : {total:4d}")
    print(f"  V1 完成       : {v1_done:4d}  ({fmt_pct(v1_done, total)})")
    print(f"  V2 完成       : {v2_done:4d}  ({fmt_pct(v2_done, total)})")
    print(f"  V1 & V2 均完成: {both_done:4d}  ({fmt_pct(both_done, total)})")
    print()

    print("─" * 72)
    print(f"  📄 参考文献总数 (已处理)   : {total_refs}")
    print()

    abs_rate = total_abs_found / total_refs if total_refs else 0
    print(f"  📝 摘要覆盖率   : {total_abs_found}/{total_refs}  "
          f"({fmt_pct(total_abs_found, total_refs)})  "
          f"|{bar(abs_rate)}|")
    print()
    print("  摘要来源明细:")
    for src in ABSTRACT_SOURCES + [k for k in abs_src_agg if k not in ABSTRACT_SOURCES]:
        cnt = abs_src_agg.get(src, 0)
        if cnt == 0:
            continue
        r = cnt / total_refs if total_refs else 0
        print(f"    {src:<18s}: {cnt:5d}  ({fmt_pct(cnt, total_refs)})  |{bar(r, 15)}|")
    print()

    doi_rate = total_doi_found / total_refs if total_refs else 0
    print(f"  🔗 DOI 覆盖率   : {total_doi_found}/{total_refs}  "
          f"({fmt_pct(total_doi_found, total_refs)})  "
          f"|{bar(doi_rate)}|")
    print()

    print("─" * 72)
    print("  📊 引用类型分布 (V2):")
    for ct in CITATION_TYPES + [k for k in ctype_agg if k not in CITATION_TYPES]:
        cnt = ctype_agg.get(ct, 0)
        if cnt == 0:
            continue
        r = cnt / total_refs if total_refs else 0
        print(f"    {ct:<12s}: {cnt:5d}  ({fmt_pct(cnt, total_refs)})  |{bar(r, 15)}|")
    print()

    if anomaly_papers:
        print("─" * 72)
        print(f"  ⚠️  异常文章 ({len(anomaly_papers)} 篇):")
        for p in anomaly_papers:
            print(f"\n  [{p['paper_id'][:50]}]")
            for a in p["anomalies"]:
                print(f"    {a}")
    print()


def print_detail_table(papers: list[dict], sort_by: str = "paper_id"):
    """打印逐文章明细表。"""

    def sort_key(p):
        if sort_by == "abstract_rate":
            total = p["v2_refs_total"] or p["v1_refs_total"] or 1
            found = p["v2_abstract_found"] if p["v2_done"] else p["v1_abstract_total"]
            return found / total
        if sort_by == "doi_rate":
            total = p["v2_doi_total"] or p["v1_refs_total"] or 1
            found = p["v2_doi_found"] if p["v2_done"] else p["v1_doi_total"]
            return found / total
        return p["paper_id"]

    papers_sorted = sorted(papers, key=sort_key)

    print("═" * 110)
    print(f"{'  Paper':<42} {'V1':^3} {'V2':^3} {'Refs':>4} "
          f"{'Abs':>4} {'Abs%':>6} {'DOI':>4} {'DOI%':>6}  "
          f"{'sup':>4} {'ctr':>4} {'drv':>4}  {'ANOM':^6}")
    print("─" * 110)

    for p in papers_sorted:
        pid    = p["paper_id"][:40]
        v1     = "✓" if p["v1_done"] else "✗"
        v2     = "✓" if p["v2_done"] else "✗"

        if p["v2_done"]:
            refs = p["v2_refs_total"]
            ab   = p["v2_abstract_found"]
            doi  = p["v2_doi_found"]
            dtot = p["v2_doi_total"]
            ct   = p["v2_citation_types"]
        elif p["v1_done"]:
            refs = p["v1_refs_total"]
            ab   = p["v1_abstract_total"]
            doi  = p["v1_doi_total"]
            dtot = refs
            ct   = {}
        else:
            refs = ab = doi = dtot = 0
            ct   = {}

        ab_pct  = f"{ab/refs*100:.0f}%" if refs else "N/A"
        doi_pct = f"{doi/dtot*100:.0f}%" if dtot else "N/A"
        sup = ct.get("supportive",  0)
        ctr = ct.get("contrastive", 0)
        drv = ct.get("derivative",  0)
        anom = "⚠️" if p["anomalies"] else ""

        print(f"  {pid:<40} {v1:^3} {v2:^3} {refs:>4} "
              f"{ab:>4} {ab_pct:>6} {doi:>4} {doi_pct:>6}  "
              f"{sup:>4} {ctr:>4} {drv:>4}  {anom:^6}")

    print("─" * 110)
    print()


# ──────────────────────────────────────────────────────────────────────────────
# 主函数
# ──────────────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description="Analyze ResearchFish output_graphs statistics")
    ap.add_argument("--output_dir", default=str(DEFAULT_OUTPUT_DIR),
                    help="Path to output_graphs directory")
    ap.add_argument("--sort", default="paper_id",
                    choices=["paper_id", "abstract_rate", "doi_rate"],
                    help="Sort detail table by this field")
    ap.add_argument("--no_detail", action="store_true",
                    help="Skip per-paper detail table")
    args = ap.parse_args()

    output_dir = Path(args.output_dir)
    if not output_dir.exists():
        print(f"Error: directory not found: {output_dir}", file=sys.stderr)
        sys.exit(1)

    all_dirs = sorted([d for d in output_dir.iterdir() if d.is_dir()])
    # 只统计已被处理过的目录（含有 worker.log 或任何 JSON 文件）
    paper_dirs = [
        d for d in all_dirs
        if any(d.glob("*.log")) or any(d.glob("*.json"))
    ]
    skipped = len(all_dirs) - len(paper_dirs)
    if not paper_dirs:
        print("No processed paper directories found.", file=sys.stderr)
        sys.exit(1)
    if skipped:
        print(f"  （跳过 {skipped} 个尚未处理的空目录）", file=sys.stderr)

    print(f"\nScanning {len(paper_dirs)} directories in {output_dir} ...", file=sys.stderr)

    papers = []
    for d in paper_dirs:
        papers.append(analyze_paper_dir(d))

    print_summary(papers)

    if not args.no_detail:
        print_detail_table(papers, sort_by=args.sort)


if __name__ == "__main__":
    main()
