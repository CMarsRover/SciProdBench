"""
批量补全 output_new 目录中缺失的 paper_graph.json。

扫描 output_new/，找出有 _hierarchy.json 但缺 _paper_graph.json 的论文，
从 output_graphs/{paper}/{paper}_v2_graph_Final.json 读取 citation 数据，
调用 LLM 做 EU-引用对齐，输出 paper_graph.json。

用法:
  # 查看待处理列表（不执行）
  python ResearchFish/batch_infer/batch_fill_paper_graph.py --dry-run

  # 正式执行（并发 3 篇）
  python ResearchFish/batch_infer/batch_fill_paper_graph.py --workers 3

  # 强制重跑（覆盖已有 paper_graph）
  python ResearchFish/batch_infer/batch_fill_paper_graph.py --workers 3 --force

  # 跳过 LLM 对齐，只合并结构（快速测试）
  python ResearchFish/batch_infer/batch_fill_paper_graph.py --skip-llm --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import traceback
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
SRC_DIR = PROJECT_ROOT / "ResearchFish" / "src"

sys.path.insert(0, str(SRC_DIR))

from build_paper_graph import (
    DIMENSIONS,
    align_batch,
    build_alignment_edges,
    build_cited_paper_node,
    build_cites_edge,
    build_eu_nodes,
    build_has_edges,
    build_hierarchy_edges,
    build_paper_node,
    load_citation_graph,
    load_hierarchy,
    load_yaml,
)
from openai import OpenAI

# ============================================================
# 目录配置（默认值，可由 CLI 参数覆盖）
# ============================================================

_DEFAULT_OUTPUT_NEW = PROJECT_ROOT / "output_new"
OUTPUT_GRAPHS = PROJECT_ROOT / "output_graphs"
CONFIG_DIR = PROJECT_ROOT / "ResearchFish" / "config"


# ============================================================
# 进度追踪
# ============================================================


class ProgressTracker:
    def __init__(self, total: int):
        self._lock = threading.Lock()
        self.total = total
        self.done = 0
        self.ok = 0
        self.failed = 0
        self._start = time.monotonic()
        self.failed_papers: list[dict] = []

    def mark_ok(self, name: str) -> None:
        with self._lock:
            self.done += 1
            self.ok += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] OK   {name}  ({elapsed:.0f}s)",
                  flush=True)

    def mark_fail(self, name: str, err: str) -> None:
        with self._lock:
            self.done += 1
            self.failed += 1
            elapsed = time.monotonic() - self._start
            self.failed_papers.append({"paper": name, "error": err[:300]})
            print(f"[{self.done}/{self.total}] FAIL {name}  ({elapsed:.0f}s)",
                  flush=True)
            print(f"  error: {err[:300]}", flush=True)

    def summary(self) -> str:
        elapsed = time.monotonic() - self._start
        lines = [
            "",
            "=" * 60,
            "  批量补全 paper_graph 完成",
            f"  总计:   {self.total}",
            f"  成功:   {self.ok}",
            f"  失败:   {self.failed}",
            f"  耗时:   {elapsed:.0f}s ({elapsed / 60:.1f}min)",
            "=" * 60,
        ]
        if self.failed_papers:
            lines.append("")
            lines.append("  失败详情:")
            for fp in self.failed_papers:
                lines.append(f"    {fp['paper']}")
                lines.append(f"      {fp['error']}")
        return "\n".join(lines)


# ============================================================
# 任务发现
# ============================================================


def _find_citation_graph(stem: str) -> Path | None:
    """按优先级查找 citation graph 文件。"""
    candidates = [
        OUTPUT_GRAPHS / stem / f"{stem}_v2_graph_Final.json",
        OUTPUT_GRAPHS / stem / f"{stem}_v1_graph.json",
        OUTPUT_GRAPHS / stem / "vlm" / f"{stem}_citation_graph.json",
    ]
    for c in candidates:
        if c.exists() and c.stat().st_size > 10:
            return c
    return None


def discover_tasks(force: bool = False,
                   output_new: Path | None = None) -> list[dict]:
    """扫描 output_new，返回缺少 paper_graph 的任务列表。"""
    root = output_new or _DEFAULT_OUTPUT_NEW
    if not root.exists():
        raise FileNotFoundError(
            f"目录不存在: {root}\n"
            "请先运行 create_filtered_output.py 创建目录。"
        )
    tasks = []
    for paper_dir in sorted(root.iterdir()):
        if not paper_dir.is_dir():
            continue
        stem = paper_dir.name
        hierarchy_path = paper_dir / f"{stem}_hierarchy.json"
        graph_out = paper_dir / f"{stem}_paper_graph.json"

        if not hierarchy_path.exists() or hierarchy_path.stat().st_size <= 10:
            continue

        if not force and graph_out.exists() and graph_out.stat().st_size > 10:
            continue

        citation_path = _find_citation_graph(stem)

        tasks.append({
            "stem": stem,
            "hierarchy": hierarchy_path,
            "citation_graph": citation_path,
            "output": graph_out,
        })

    return tasks


# ============================================================
# 单篇处理
# ============================================================


def _build_graph(task: dict, client, model: str,
                 batch_size: int, delay: float,
                 skip_llm: bool) -> None:
    """构建单篇论文的 paper_graph.json。"""
    hierarchy_path = task["hierarchy"]
    citation_path = task["citation_graph"]
    output_path = task["output"]

    paper_id, units, hier_edges, layers = load_hierarchy(str(hierarchy_path))

    if citation_path:
        anchor, refs = load_citation_graph(str(citation_path))
    else:
        anchor, refs = {}, []

    unit_map = {u["local_id"]: u for u in units}
    dim_counts = Counter(u["dimension"] for u in units)

    nodes: list[dict] = []
    relationships: list[dict] = []

    nodes.append(build_paper_node(paper_id, anchor))
    nodes.extend(build_eu_nodes(paper_id, units))
    relationships.extend(build_has_edges(paper_id, units))
    relationships.extend(build_hierarchy_edges(paper_id, hier_edges, unit_map))

    all_align_results: list[dict] = []

    if not skip_llm and refs and units:
        pending = list(refs)
        batches = [pending[i:i + batch_size]
                   for i in range(0, len(pending), batch_size)]
        for bi, batch in enumerate(batches):
            results = align_batch(client, model, batch, units)
            all_align_results.extend(results)
            if bi < len(batches) - 1:
                time.sleep(delay)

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

    output = {
        "paper_id": paper_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sources": {
            "hierarchy": str(hierarchy_path),
            "citation_graph": str(citation_path) if citation_path else None,
        },
        "statistics": {
            "total_nodes": len(nodes),
            "total_relationships": len(relationships),
            "eu_nodes": len(units),
            "hierarchy_edges": len(hier_edges),
            "cited_papers": len(refs),
            "alignment_edges": sum(len(r["alignments"])
                                   for r in all_align_results),
            "dimensions": dict(dim_counts),
        },
        "layers": layers,
        "nodes": nodes,
        "relationships": relationships,
        "alignment_details": all_align_results,
    }

    Path(output_path).write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")


def _run_one(task: dict, client, model: str, batch_size: int,
             delay: float, skip_llm: bool, tracker: ProgressTracker) -> None:
    stem = task["stem"]
    try:
        _build_graph(task, client, model, batch_size, delay, skip_llm)
        tracker.mark_ok(stem)
    except Exception as e:
        tracker.mark_fail(stem, f"{type(e).__name__}: {e}")
        traceback.print_exc()


# ============================================================
# 主入口
# ============================================================


def main() -> None:
    ap = argparse.ArgumentParser(
        description="批量补全 output_new 中缺失的 paper_graph.json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--config", type=Path,
                    default=CONFIG_DIR / "gpt.yaml",
                    help="API 配置 YAML (default: config/gpt.yaml)")
    ap.add_argument("--workers", type=int, default=3,
                    help="并发论文数 (default: 3)")
    ap.add_argument("--batch-size", type=int, default=8,
                    help="每批对齐的引用数 (default: 8)")
    ap.add_argument("--delay", type=float, default=1.0,
                    help="批次间延迟秒数 (default: 1.0)")
    ap.add_argument("--force", action="store_true",
                    help="强制重跑，覆盖已有 paper_graph")
    ap.add_argument("--skip-llm", action="store_true",
                    help="跳过 LLM 对齐，仅合并结构（用于调试）")
    ap.add_argument("--limit", type=int, default=0,
                    help="限制处理数量 (0=全部)")
    ap.add_argument("--model", default=None,
                    help="覆盖配置中的模型名")
    ap.add_argument("--dry-run", action="store_true",
                    help="只列出任务，不执行")
    ap.add_argument("--output-new", type=Path, default=None,
                    help="论文目录根路径 (default: output_new/)")
    args = ap.parse_args()

    output_new_dir = args.output_new or _DEFAULT_OUTPUT_NEW
    tasks = discover_tasks(force=args.force, output_new=output_new_dir)

    # 分类统计
    no_citation = [t for t in tasks if t["citation_graph"] is None]
    has_citation = [t for t in tasks if t["citation_graph"] is not None]

    if args.limit > 0:
        has_citation = has_citation[:args.limit]

    cfg = load_yaml(args.config)
    api_key = cfg.get("api_key", "")
    base_url = cfg.get("api_base_url")
    model = args.model or cfg.get("model_name", "gpt-4o")

    print("=" * 60)
    print("  批量补全 output_new paper_graph")
    print("=" * 60)
    print(f"  output_new:       {output_new_dir}")
    print(f"  output_graphs:    {OUTPUT_GRAPHS}")
    print(f"  model:            {model}")
    print(f"  workers:          {args.workers}")
    print(f"  batch-size:       {args.batch_size}")
    print(f"  skip-llm:         {args.skip_llm}")
    print(f"  force:            {args.force}")
    print()
    print(f"  待处理 (有citation):   {len(has_citation)} 篇")
    print(f"  跳过 (无citation数据): {len(no_citation)} 篇")
    if no_citation:
        for t in no_citation:
            print(f"    - {t['stem']}")
    print("=" * 60, flush=True)

    if args.dry_run:
        print()
        for i, t in enumerate(has_citation, 1):
            cg = t["citation_graph"]
            print(f"  {i:4d}. {t['stem']}")
            print(f"        citation: {cg.name if cg else 'NONE'}")
        print(f"\n[DRY-RUN] 将处理 {len(has_citation)} 篇论文")
        return

    if not has_citation:
        print("\n[INFO] 无待处理任务")
        return

    client = (OpenAI(api_key=api_key, base_url=base_url)
               if base_url else OpenAI(api_key=api_key))

    tracker = ProgressTracker(len(has_citation))
    print(f"\n开始处理 {len(has_citation)} 篇论文...\n", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                _run_one, task, client, model,
                args.batch_size, args.delay, args.skip_llm, tracker
            ): task
            for task in has_citation
        }
        try:
            for fut in as_completed(futures):
                fut.result()
        except KeyboardInterrupt:
            print("\n[INTERRUPTED] 等待运行中的任务完成...", flush=True)
            pool.shutdown(wait=True, cancel_futures=True)

    print(tracker.summary())

    summary_path = output_new_dir / "fill_paper_graph.log"
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            from datetime import datetime
            f.write(f"\n--- {datetime.now().isoformat()} ---\n")
            f.write(tracker.summary())
            f.write("\n")
        print(f"\n  日志写入: {summary_path}")
    except Exception:
        pass


if __name__ == "__main__":
    main()
