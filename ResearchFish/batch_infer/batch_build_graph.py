"""
批量构建层级关系和完整图谱 (Step 5 + Step 6)。

扫描 output/ 下的所有论文目录，按优先级选择最佳版本的 EU 文件，
依次执行 hierarchy 构建和 paper_graph 构建。

用法:
  # 查看将要处理的任务（不执行）
  python src/batch_build_graph.py --config config/gemini.yaml --dry-run

  # 执行全部（跳过已有结果）
  python src/batch_build_graph.py --config config/gemini.yaml --workers 4

  # 强制重新生成（不跳过）
  python src/batch_build_graph.py --config config/gemini.yaml --workers 4 --no-skip

  # 只跑 Step 5（hierarchy）
  python src/batch_build_graph.py --config config/gemini.yaml --workers 4 --only hierarchy

  # 只跑 Step 6（paper_graph）
  python src/batch_build_graph.py --config config/gemini.yaml --workers 4 --only graph

  # 限制处理数量
  python src/batch_build_graph.py --config config/gemini.yaml --workers 2 --limit 5
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.build_epistemic_hierarchy import (
    Config,
    load_config,
    load_system_prompt,
    load_units_file,
    process_single_paper,
)
from src.build_paper_graph import (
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
    DIMENSIONS,
    _write_output,
)
from openai import OpenAI

# ============================================================
# EU 文件版本优先级
# ============================================================

EU_PRIORITIES = [
    "_epistemic_units_corrected_NEW3.json",
    "_epistemic_units_NEW3.json",
    "_epistemic_units_corrected.json",
    "_epistemic_units.json",
]

HIERARCHY_PRIORITIES = [
    "_hierarchy_NEW3.json",
    "_hierarchy.json",
]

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
        self.skipped = 0
        self._start = time.monotonic()

    def mark_ok(self, name: str, step: str = "") -> None:
        with self._lock:
            self.done += 1
            self.ok += 1
            elapsed = time.monotonic() - self._start
            tag = f" [{step}]" if step else ""
            print(f"[{self.done}/{self.total}] OK{tag}  {name}  ({elapsed:.0f}s)")

    def mark_fail(self, name: str, err: str) -> None:
        with self._lock:
            self.done += 1
            self.failed += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] FAIL {name}  ({elapsed:.0f}s)")
            print(f"  error: {err[:200]}")

    def mark_skip(self, name: str, reason: str = "") -> None:
        with self._lock:
            self.skipped += 1
            tag = f" ({reason})" if reason else ""
            print(f"  SKIP {name}{tag}")

    def summary(self) -> str:
        elapsed = time.monotonic() - self._start
        return (
            f"\n{'='*60}\n"
            f"  Total:   {self.total}\n"
            f"  OK:      {self.ok}\n"
            f"  Failed:  {self.failed}\n"
            f"  Skipped: {self.skipped}\n"
            f"  Elapsed: {elapsed:.1f}s\n"
            f"{'='*60}"
        )


# ============================================================
# 文件发现
# ============================================================


def _find_best_file(vlm_dir: Path, paper_stem: str,
                    suffixes: list[str]) -> Path | None:
    """按优先级查找最佳版本文件。"""
    for suffix in suffixes:
        candidate = vlm_dir / f"{paper_stem}{suffix}"
        if candidate.exists() and candidate.stat().st_size > 10:
            return candidate
    return None


def discover_tasks(
    output_root: Path,
    skip_existing: bool = True,
    only: str | None = None,
) -> list[dict]:
    """扫描 output/ 目录，生成任务列表。

    每个任务包含:
      - paper_dir:        论文目录名
      - vlm_dir:          vlm 子目录路径
      - paper_stem:       论文 ID（文件名前缀）
      - eu_file:          最佳 EU 文件路径
      - hierarchy_file:   已有的 hierarchy 文件（可能为 None）
      - citation_graph:   citation_graph 文件路径
      - need_hierarchy:   是否需要构建 hierarchy
      - need_graph:       是否需要构建 paper_graph
    """
    tasks = []
    for paper_dir in sorted(output_root.iterdir()):
        if not paper_dir.is_dir():
            continue
        vlm_dir = paper_dir / "vlm"
        if not vlm_dir.exists():
            continue

        paper_stem = paper_dir.name

        eu_file = _find_best_file(vlm_dir, paper_stem, EU_PRIORITIES)
        if not eu_file:
            continue

        citation_graph = vlm_dir / f"{paper_stem}_citation_graph.json"
        if not citation_graph.exists():
            continue

        hierarchy_file = _find_best_file(vlm_dir, paper_stem,
                                         HIERARCHY_PRIORITIES)

        # 确定输出文件名：与 EU 版本匹配
        eu_version = ""
        if "_corrected_NEW3" in eu_file.name:
            eu_version = "_NEW3"
        elif "_NEW3" in eu_file.name and "_corrected" not in eu_file.name:
            eu_version = "_NEW3"

        hierarchy_out = vlm_dir / f"{paper_stem}_hierarchy{eu_version}.json"
        graph_out = vlm_dir / f"{paper_stem}_paper_graph.json"

        need_hierarchy = True
        need_graph = True

        if skip_existing:
            if hierarchy_file and hierarchy_file.exists():
                need_hierarchy = False
                hierarchy_out = hierarchy_file
            if graph_out.exists() and graph_out.stat().st_size > 100:
                need_graph = False

        if only == "hierarchy":
            need_graph = False
        elif only == "graph":
            need_hierarchy = False
            if not hierarchy_file:
                continue

        if not need_hierarchy and not need_graph:
            continue

        tasks.append({
            "paper_dir":      paper_dir.name,
            "vlm_dir":        vlm_dir,
            "paper_stem":     paper_stem,
            "eu_file":        eu_file,
            "hierarchy_file": hierarchy_file,
            "hierarchy_out":  hierarchy_out,
            "citation_graph": citation_graph,
            "graph_out":      graph_out,
            "need_hierarchy": need_hierarchy,
            "need_graph":     need_graph,
        })

    return tasks


# ============================================================
# 单任务执行
# ============================================================


def run_hierarchy(task: dict, cfg: Config, sys_prompt: str) -> Path:
    """执行 Step 5: 构建 hierarchy。返回输出文件路径。"""
    eu_path = task["eu_file"]
    output_path = task["hierarchy_out"]

    process_single_paper(
        input_path=eu_path,
        output_path=output_path,
        cfg=cfg,
        system_prompt=sys_prompt,
    )

    return output_path


def run_graph(task: dict, client, model: str,
              batch_size: int = 8, delay: float = 1.0) -> Path:
    """执行 Step 6: 构建 paper_graph。返回输出文件路径。"""
    from collections import Counter

    hierarchy_path = task.get("hierarchy_file") or task["hierarchy_out"]
    graph_path = task["citation_graph"]
    output_path = task["graph_out"]

    paper_id, units, hier_edges, layers = load_hierarchy(str(hierarchy_path))
    anchor, refs = load_citation_graph(str(graph_path))
    unit_map = {u["local_id"]: u for u in units}
    dim_counts = Counter(u["dimension"] for u in units)

    nodes = []
    relationships = []

    nodes.append(build_paper_node(paper_id, anchor))
    nodes.extend(build_eu_nodes(paper_id, units))
    relationships.extend(build_has_edges(paper_id, units))
    relationships.extend(build_hierarchy_edges(paper_id, hier_edges, unit_map))

    all_align_results = []
    if refs and units:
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
        "paper_id":     paper_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sources": {
            "hierarchy":      str(hierarchy_path),
            "citation_graph": str(graph_path),
        },
        "statistics": {
            "total_nodes":         len(nodes),
            "total_relationships": len(relationships),
            "eu_nodes":            len(units),
            "hierarchy_edges":     len(hier_edges),
            "cited_papers":        len(refs),
            "alignment_edges":     sum(len(r["alignments"])
                                       for r in all_align_results),
            "dimensions":          dict(dim_counts),
        },
        "layers":            layers,
        "nodes":             nodes,
        "relationships":     relationships,
        "alignment_details": all_align_results,
    }

    Path(output_path).write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    return output_path


def _run_one(task: dict, cfg: Config, sys_prompt: str,
             client, model: str, batch_size: int, delay: float,
             tracker: ProgressTracker) -> None:
    """执行单篇论文的 hierarchy + graph 构建。"""
    name = task["paper_stem"]

    try:
        if task["need_hierarchy"]:
            hier_out = run_hierarchy(task, cfg, sys_prompt)
            task["hierarchy_file"] = hier_out
            tracker.mark_ok(name, "hierarchy")

        if task["need_graph"]:
            run_graph(task, client, model, batch_size, delay)
            tracker.mark_ok(name, "graph")

    except Exception as e:
        tracker.mark_fail(name, f"{type(e).__name__}: {e}")
        traceback.print_exc()


# ============================================================
# 主入口
# ============================================================


def main() -> None:
    ap = argparse.ArgumentParser(
        description="批量构建层级关系和完整图谱 (Step 5 + Step 6)")
    ap.add_argument("--config", required=True, type=Path,
                    help="API 配置 YAML (如 config/gemini.yaml)")
    ap.add_argument("--output-root", type=Path, default=Path("output"),
                    help="output 根目录 (default: output)")
    ap.add_argument("--workers", type=int, default=2,
                    help="并发线程数 (default: 2)")
    ap.add_argument("--batch-size", type=int, default=8,
                    help="每批对齐的引用数 (default: 8)")
    ap.add_argument("--delay", type=float, default=1.5,
                    help="批次间延迟秒数 (default: 1.5)")
    ap.add_argument("--no-skip", action="store_true",
                    help="不跳过已存在的结果，强制重新生成")
    ap.add_argument("--only", choices=["hierarchy", "graph"], default=None,
                    help="只跑某一步 (hierarchy 或 graph)")
    ap.add_argument("--limit", type=int, default=0,
                    help="限制处理数量 (0=不限)")
    ap.add_argument("--model", default=None,
                    help="覆盖配置中的模型名")
    ap.add_argument("--dry-run", action="store_true",
                    help="只列出任务，不实际执行")
    args = ap.parse_args()

    cfg = load_config(args.config)
    if args.model:
        cfg.model_name = args.model

    sys_prompt = load_system_prompt()

    tasks = discover_tasks(
        output_root=args.output_root,
        skip_existing=not args.no_skip,
        only=args.only,
    )

    if args.limit > 0:
        tasks = tasks[:args.limit]

    print(f"[INFO] 发现 {len(tasks)} 个待处理任务")
    need_h = sum(1 for t in tasks if t["need_hierarchy"])
    need_g = sum(1 for t in tasks if t["need_graph"])
    print(f"  需要 hierarchy: {need_h}")
    print(f"  需要 graph:     {need_g}")
    print(f"  workers:        {args.workers}")
    print(f"  model:          {cfg.model_name}")
    print()

    if args.dry_run:
        for i, t in enumerate(tasks, 1):
            steps = []
            if t["need_hierarchy"]:
                steps.append("hierarchy")
            if t["need_graph"]:
                steps.append("graph")
            print(f"  {i:3d}. {t['paper_stem']}")
            print(f"       EU:    {t['eu_file'].name}")
            print(f"       steps: {', '.join(steps)}")
        print(f"\n[DRY-RUN] 将处理 {len(tasks)} 篇论文")
        return

    if not tasks:
        print("[INFO] 无待处理任务")
        return

    client = OpenAI(api_key=cfg.api_key, base_url=cfg.api_base_url) \
        if cfg.api_base_url else OpenAI(api_key=cfg.api_key)

    tracker = ProgressTracker(need_h + need_g)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                _run_one, task, cfg, sys_prompt, client,
                cfg.model_name, args.batch_size, args.delay, tracker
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


if __name__ == "__main__":
    main()
