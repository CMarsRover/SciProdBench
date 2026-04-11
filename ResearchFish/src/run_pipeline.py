"""
ResearchFish 全流水线编排脚本 (Step 2→3→4→5→6)

采用 **逐论文串行流水线** 模式：
  每篇论文独立走完 Step 2→3→4→5→6 全流程后，再处理下一篇。
  多篇论文之间通过线程池并发。

步骤:
  Step 2: Gemini EU 抽取        → _epistemic_units.json
  Step 3: Claude 审校           → _review_claude.json
  Step 4: GPT/Gemini 修正       → _epistemic_units_corrected.json
  Step 5: 层级关系构建           → _hierarchy.json
  Step 6: 完整图谱构建           → _paper_graph.json

用法:
  # 查看将要处理的论文列表
  python src/run_pipeline.py --dry-run

  # 小批量测试 3 篇
  python src/run_pipeline.py --workers 2 --limit 3

  # 全量执行（跳过已完成的步骤/论文）
  python src/run_pipeline.py --workers 4

  # 强制全量重跑
  python src/run_pipeline.py --workers 4 --force

  # 从 Step 5 开始（前 4 步已完成）
  python src/run_pipeline.py --from-step 5 --workers 4
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from tqdm import tqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

sys.path.insert(0, str(SCRIPT_DIR))

from extract_epistemic_units_gemini import (
    Config as GeminiConfig,
    load_config as load_gemini_config,
    load_yaml,
    run_one_file as extract_one,
)
from validate_epistemic_units_claude import (
    load_config as load_claude_config,
    load_skill_prompt as load_claude_skill,
    validate_one,
)
from decoupled_epistemic_review import (
    fix_one,
    load_skill_prompt as load_fix_skill,
)
from build_epistemic_hierarchy import (
    Config as HierConfig,
    load_config as load_hier_config,
    load_system_prompt as load_hier_sys_prompt,
    process_single_paper,
)
from build_paper_graph import (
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
    DIMENSIONS,
)
from openai import OpenAI

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("Pipeline")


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
        self.failed_papers: list[dict] = []

    def mark_ok(self, name: str) -> None:
        with self._lock:
            self.done += 1
            self.ok += 1
            elapsed = time.monotonic() - self._start
            msg = f"[{self.done}/{self.total}] OK  {name}  ({elapsed:.0f}s)"
            if HAS_TQDM:
                tqdm.write(msg)
            else:
                print(msg, flush=True)

    def mark_fail(self, name: str, step: int, err: str) -> None:
        with self._lock:
            self.done += 1
            self.failed += 1
            elapsed = time.monotonic() - self._start
            self.failed_papers.append({
                "paper": name, "step": step, "error": err[:200]
            })
            msg = f"[{self.done}/{self.total}] FAIL {name} @Step{step} ({elapsed:.0f}s)"
            if HAS_TQDM:
                tqdm.write(msg)
                tqdm.write(f"  error: {err[:200]}")
            else:
                print(msg, flush=True)
                print(f"  error: {err[:200]}", flush=True)

    def mark_skip(self, name: str) -> None:
        with self._lock:
            self.skipped += 1

    def summary(self) -> str:
        elapsed = time.monotonic() - self._start
        lines = [
            "",
            "=" * 60,
            f"  Pipeline Summary",
            f"  Total papers:  {self.total}",
            f"  Completed:     {self.ok}",
            f"  Failed:        {self.failed}",
            f"  Skipped:       {self.skipped}",
            f"  Elapsed:       {elapsed:.0f}s ({elapsed/60:.1f}min)",
            "=" * 60,
        ]
        if self.failed_papers:
            lines.append("")
            lines.append("  Failed papers:")
            for fp in self.failed_papers:
                lines.append(
                    f"    Step {fp['step']}: {fp['paper']}")
                lines.append(
                    f"           {fp['error']}")
            lines.append("")
        return "\n".join(lines)


# ============================================================
# 论文任务发现
# ============================================================

def discover_papers(
    output_root: Path,
    from_step: int = 2,
    force: bool = False,
) -> list[dict[str, Any]]:
    """扫描 output/ 目录，返回需要处理的论文列表。"""
    papers = []
    for paper_dir in sorted(output_root.iterdir()):
        if not paper_dir.is_dir():
            continue
        vlm_dir = paper_dir / "vlm"
        if not vlm_dir.exists():
            continue

        stem = paper_dir.name

        restored = vlm_dir / f"{stem}_restored_sections.json"
        if not restored.exists():
            continue

        eu_file = vlm_dir / f"{stem}_epistemic_units.json"
        review_file = vlm_dir / f"{stem}_review_claude.json"
        corrected_file = vlm_dir / f"{stem}_epistemic_units_corrected.json"
        hierarchy_file = vlm_dir / f"{stem}_hierarchy.json"
        citation_graph = vlm_dir / f"{stem}_citation_graph.json"
        paper_graph = vlm_dir / f"{stem}_paper_graph.json"

        need = {
            2: force or not _file_ok(eu_file),
            3: force or not _file_ok(review_file),
            4: force or not _file_ok(corrected_file),
            5: force or not _file_ok(hierarchy_file),
            6: force or not _file_ok(paper_graph),
        }

        for s in range(2, from_step):
            need[s] = False

        if not any(need[s] for s in range(from_step, 7)):
            continue

        papers.append({
            "stem": stem,
            "vlm_dir": vlm_dir,
            "restored": restored,
            "eu_file": eu_file,
            "review_file": review_file,
            "corrected_file": corrected_file,
            "hierarchy_file": hierarchy_file,
            "citation_graph": citation_graph,
            "paper_graph": paper_graph,
            "need": need,
        })

    return papers


def _file_ok(p: Path) -> bool:
    return p.exists() and p.stat().st_size > 10


# ============================================================
# 单篇论文全流程
# ============================================================

def process_one_paper(
    paper: dict[str, Any],
    configs: dict[str, Any],
    from_step: int,
    tracker: ProgressTracker,
) -> None:
    """对单篇论文按顺序执行 Step 2→3→4→5→6。"""
    stem = paper["stem"]
    vlm = paper["vlm_dir"]

    try:
        # ── Step 2: Gemini EU 抽取 ──
        if paper["need"][2] and from_step <= 2:
            extract_one(
                restored_path=paper["restored"],
                output_path=paper["eu_file"],
                cfg=configs["gemini_cfg"],
                system_prompt=configs["sys_prompt"],
            )

        # ── Step 3: Claude 审校 ──
        eu_for_review = paper["eu_file"]
        if paper["need"][3] and from_step <= 3:
            if not _file_ok(eu_for_review):
                raise FileNotFoundError(
                    f"Step 3 需要 EU 文件但不存在: {eu_for_review}")
            validate_one(
                units_path=eu_for_review,
                restored_path=paper["restored"],
                report_path=paper["review_file"],
                cfg=configs["claude_cfg"],
                skill_prompt=configs["claude_skill"],
                sys_prompt=configs["sys_prompt"],
            )

        # ── Step 4: GPT/Gemini 修正 ──
        if paper["need"][4] and from_step <= 4:
            if not _file_ok(paper["review_file"]):
                raise FileNotFoundError(
                    f"Step 4 需要 review 文件但不存在: {paper['review_file']}")
            fix_one(
                units_path=eu_for_review,
                review_path=paper["review_file"],
                output_path=paper["corrected_file"],
                cfg=configs["gpt_cfg"],
                skill_prompt=configs["fix_skill"],
            )

        # ── Step 5: 层级关系构建 ──
        corrected = paper["corrected_file"]
        if paper["need"][5] and from_step <= 5:
            if not _file_ok(corrected):
                raise FileNotFoundError(
                    f"Step 5 需要 corrected 文件但不存在: {corrected}")
            process_single_paper(
                input_path=corrected,
                output_path=paper["hierarchy_file"],
                cfg=configs["hier_cfg"],
                system_prompt=configs["hier_sys_prompt"],
            )

        # ── Step 6: 完整图谱构建 ──
        if paper["need"][6] and from_step <= 6:
            if not _file_ok(paper["hierarchy_file"]):
                raise FileNotFoundError(
                    f"Step 6 需要 hierarchy 文件但不存在: {paper['hierarchy_file']}")
            if not _file_ok(paper["citation_graph"]):
                raise FileNotFoundError(
                    f"Step 6 需要 citation_graph 但不存在: {paper['citation_graph']}")
            _run_graph_step(paper, configs)

        tracker.mark_ok(stem)

    except Exception as e:
        failed_step = _detect_failed_step(paper, from_step)
        tracker.mark_fail(stem, failed_step, f"{type(e).__name__}: {e}")
        traceback.print_exc()


def _run_graph_step(paper: dict, configs: dict) -> None:
    """Step 6: 构建完整图谱。"""
    from collections import Counter

    hierarchy_path = paper["hierarchy_file"]
    graph_path = paper["citation_graph"]
    output_path = paper["paper_graph"]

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

    client = configs["graph_client"]
    model = configs["graph_model"]

    all_align_results = []
    if refs and units:
        batch_size = 8
        pending = list(refs)
        batches = [pending[i:i + batch_size]
                   for i in range(0, len(pending), batch_size)]
        for bi, batch in enumerate(batches):
            results = align_batch(client, model, batch, units)
            all_align_results.extend(results)
            if bi < len(batches) - 1:
                time.sleep(1.0)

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
            "citation_graph": str(graph_path),
        },
        "statistics": {
            "total_nodes": len(nodes),
            "total_relationships": len(relationships),
            "eu_nodes": len(units),
            "hierarchy_edges": len(hier_edges),
            "cited_papers": len(refs),
            "alignment_edges": sum(
                len(r["alignments"]) for r in all_align_results),
            "dimensions": dict(dim_counts),
        },
        "layers": layers,
        "nodes": nodes,
        "relationships": relationships,
        "alignment_details": all_align_results,
    }

    Path(output_path).write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")


def _detect_failed_step(paper: dict, from_step: int) -> int:
    """根据文件状态推断失败步骤。"""
    for s, f in [
        (2, paper["eu_file"]),
        (3, paper["review_file"]),
        (4, paper["corrected_file"]),
        (5, paper["hierarchy_file"]),
        (6, paper["paper_graph"]),
    ]:
        if s < from_step:
            continue
        if paper["need"][s] and not _file_ok(f):
            return s
    return 6


# ============================================================
# 配置加载
# ============================================================

def load_all_configs(args: argparse.Namespace) -> dict[str, Any]:
    """一次性加载所有步骤需要的配置。"""
    config_dir = PROJECT_ROOT / "config"

    gemini_path = args.config_gemini or config_dir / "gemini.yaml"
    claude_path = args.config_claude or config_dir / "Claude.yaml"
    gpt_path = args.config_gpt or config_dir / "gpt.yaml"
    hier_path = args.config_hierarchy or gemini_path
    graph_path = args.config_graph or gemini_path

    sys_yaml = load_yaml(
        PROJECT_ROOT / "prompts" / "bioinformatics_sys.yaml")
    sys_prompt = str(sys_yaml.get("content", "")).strip()

    gemini_cfg = load_gemini_config(gemini_path)
    claude_cfg = load_claude_config(claude_path)
    gpt_cfg = load_gemini_config(gpt_path)
    hier_cfg = load_hier_config(hier_path)

    graph_cfg = load_gemini_config(graph_path)
    client_kwargs: dict[str, Any] = {"api_key": graph_cfg.api_key}
    if graph_cfg.api_base_url:
        client_kwargs["base_url"] = graph_cfg.api_base_url
    graph_client = OpenAI(**client_kwargs)

    return {
        "gemini_cfg": gemini_cfg,
        "claude_cfg": claude_cfg,
        "gpt_cfg": gpt_cfg,
        "hier_cfg": hier_cfg,
        "sys_prompt": sys_prompt,
        "hier_sys_prompt": load_hier_sys_prompt(),
        "claude_skill": load_claude_skill(),
        "fix_skill": load_fix_skill(),
        "graph_client": graph_client,
        "graph_model": graph_cfg.model_name,
    }


# ============================================================
# 主入口
# ============================================================

def main() -> None:
    ap = argparse.ArgumentParser(
        description="ResearchFish 全流水线 — 逐论文串行，多论文并发",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    ap.add_argument("--output-root", type=Path,
                    default=PROJECT_ROOT / "output",
                    help="output 根目录")
    ap.add_argument("--workers", type=int, default=3,
                    help="并发论文数 (default: 3)")
    ap.add_argument("--from-step", type=int, default=2,
                    choices=[2, 3, 4, 5, 6],
                    help="从第几步开始 (default: 2)")
    ap.add_argument("--limit", type=int, default=0,
                    help="限制处理论文数量 (0=不限)")
    ap.add_argument("--force", action="store_true",
                    help="强制重跑所有步骤（覆盖已有结果）")
    ap.add_argument("--dry-run", action="store_true",
                    help="只列出任务，不实际执行")

    grp = ap.add_argument_group("模型配置 (可选覆盖)")
    grp.add_argument("--config-gemini", type=Path, default=None,
                     help="Step 2 / 默认配置 (default: config/gemini.yaml)")
    grp.add_argument("--config-claude", type=Path, default=None,
                     help="Step 3 配置 (default: config/Claude.yaml)")
    grp.add_argument("--config-gpt", type=Path, default=None,
                     help="Step 4 配置 (default: config/gpt.yaml)")
    grp.add_argument("--config-hierarchy", type=Path, default=None,
                     help="Step 5 配置 (default: 同 gemini)")
    grp.add_argument("--config-graph", type=Path, default=None,
                     help="Step 6 配置 (default: 同 gemini)")

    args = ap.parse_args()

    papers = discover_papers(
        output_root=args.output_root,
        from_step=args.from_step,
        force=args.force,
    )

    if args.limit > 0:
        papers = papers[:args.limit]

    # 统计每步需要处理的数量
    step_counts = {s: sum(1 for p in papers if p["need"][s]) for s in range(2, 7)}

    print("=" * 60)
    print("  ResearchFish Pipeline (per-paper sequential)")
    print("=" * 60)
    print(f"  output root:  {args.output_root}")
    print(f"  workers:      {args.workers}")
    print(f"  from step:    {args.from_step}")
    print(f"  force:        {args.force}")
    print(f"  papers:       {len(papers)}")
    print()
    for s in range(2, 7):
        names = {
            2: "Gemini EU 抽取",
            3: "Claude 审校",
            4: "GPT 修正",
            5: "层级关系构建",
            6: "完整图谱构建",
        }
        print(f"  Step {s} ({names[s]}): {step_counts[s]} 篇待处理")
    print("=" * 60, flush=True)

    if args.dry_run:
        print()
        for i, p in enumerate(papers, 1):
            steps = [str(s) for s in range(2, 7) if p["need"][s]]
            print(f"  {i:3d}. {p['stem']}")
            print(f"       需要: Step {', '.join(steps)}")
        print(f"\n[DRY-RUN] 共 {len(papers)} 篇论文待处理")
        return

    if not papers:
        print("\n[INFO] 所有论文已处理完毕，无需操作")
        return

    configs = load_all_configs(args)
    tracker = ProgressTracker(len(papers))

    print(f"\n开始处理 {len(papers)} 篇论文...\n", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                process_one_paper, paper, configs, args.from_step, tracker
            ): paper
            for paper in papers
        }
        try:
            for fut in as_completed(futures):
                fut.result()
        except KeyboardInterrupt:
            print("\n[INTERRUPTED] 等待运行中的论文完成...",
                  flush=True)
            pool.shutdown(wait=True, cancel_futures=True)

    print(tracker.summary())

    # 写入 batch summary log
    summary_path = args.output_root / "pipeline_summary.log"
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.now().isoformat()} ---\n")
            f.write(tracker.summary())
            f.write("\n")
        print(f"  Summary written to: {summary_path}")
    except Exception:
        pass


if __name__ == "__main__":
    main()
