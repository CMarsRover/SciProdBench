"""Render the manual-review HTML page from generated question batches.

Reads ``runs/<paper_id>/all_questions.json`` for every completed paper in the
generation record, runs lightweight auto checks, computes per-paper and global
statistics, then emits a single self-contained HTML file at
``review/index.html`` with all data embedded inline.

Usage:
    python build_review_html.py
    python build_review_html.py --output review/index.html
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from auto_checks import AutoCheckResult, derived_question_count, run_checks

logger = logging.getLogger("build_review_html")

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
BATCH_REVIEW: Final[Path] = REPO_ROOT / "ResearchFish" / "batch_review"
RUNS_DIR: Final[Path] = BATCH_REVIEW / "runs"
RECORD_PATH: Final[Path] = BATCH_REVIEW / "generation_record.json"
REVIEW_DIR: Final[Path] = BATCH_REVIEW / "review"
DEFAULT_OUTPUT: Final[Path] = REVIEW_DIR / "index.html"


# ───────────────────────── data assembly ─────────────────────────────────────

UNKNOWN_GROUP: Final[str] = "(no group)"


@dataclass(frozen=True)
class PaperBatch:
    paper_id: str
    group: str
    elapsed_seconds: float | None
    total_generated: int
    total_final: int
    total_passed: int
    total_failed: int
    dimension_profile: dict[str, Any]
    research_phase_distribution: dict[str, int]
    questions: list[dict[str, Any]]


def load_paper_batch(paper_id: str, group: str) -> PaperBatch | None:
    """Load and normalize a single paper's question batch."""
    path = RUNS_DIR / paper_id / "all_questions.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return PaperBatch(
        paper_id=data.get("paper_id", paper_id),
        group=group,
        elapsed_seconds=data.get("elapsed_seconds"),
        total_generated=data.get("total_generated", 0),
        total_final=data.get("total_final", 0),
        total_passed=data.get("total_passed", 0),
        total_failed=data.get("total_failed", 0),
        dimension_profile=data.get("dimension_profile", {}),
        research_phase_distribution=data.get("research_phase_distribution", {}),
        questions=list(data.get("questions", [])),
    )


def load_completed_papers() -> list[PaperBatch]:
    if not RECORD_PATH.exists():
        logger.warning("no generation_record.json at %s", RECORD_PATH)
        return []
    rec = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
    runs = rec.get("runs", {})
    completed = [
        (pid, info) for pid, info in runs.items()
        if info.get("status") == "completed"
    ]
    # Sort by (group, paper_id) so the sidebar groups stay deterministic and
    # contiguous; alphabetical group order naturally yields run1 < run2.
    completed.sort(key=lambda x: (x[1].get("group") or UNKNOWN_GROUP, x[0]))

    batches: list[PaperBatch] = []
    for pid, info in completed:
        group = info.get("group") or UNKNOWN_GROUP
        b = load_paper_batch(pid, group=group)
        if b is not None:
            batches.append(b)
        else:
            logger.warning("missing all_questions.json for %s", pid)
    return batches


# ───────────────────────── stats computation ─────────────────────────────────

def _strategy_stats(questions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_strategy: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for q in questions:
        strat = q.get("sampling_strategy") or q.get("metadata", {}).get("sampling_strategy") or "unknown"
        by_strategy[strat].append(q)
    return {
        strat: {
            "count": len(qs),
            "passed": sum(1 for q in qs if q.get("passed")),
            "pass_rate": (
                sum(1 for q in qs if q.get("passed")) / len(qs) if qs else 0.0
            ),
            "avg_overall": (
                statistics.mean(q.get("overall_score", 0.0) for q in qs) if qs else 0.0
            ),
        }
        for strat, qs in by_strategy.items()
    }


def _dimension_stats(questions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_dim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for q in questions:
        scores = q.get("scores") or {}
        for dim_name, s in scores.items():
            if not isinstance(s, dict):
                continue
            if not s.get("applicable", True):
                continue
            by_dim[dim_name].append({
                "score": s.get("score", 0.0),
                "passed": bool(s.get("passed")),
            })
    return {
        dim: {
            "n": len(entries),
            "avg_score": (
                statistics.mean(e["score"] for e in entries) if entries else 0.0
            ),
            "pass_rate": (
                sum(1 for e in entries if e["passed"]) / len(entries)
                if entries else 0.0
            ),
        }
        for dim, entries in by_dim.items()
    }


def _auto_check_summary(checks: list[AutoCheckResult]) -> dict[str, Any]:
    if not checks:
        return {
            "n": 0,
            "internal_ref_rate": 0.0,
            "context_ref_rate": 0.0,
            "bilingual_rate": 0.0,
            "multi_question_rate": 0.0,
            "avg_char_length": 0,
        }
    n = len(checks)
    return {
        "n": n,
        "internal_ref_rate": sum(1 for c in checks if c.has_internal_ref) / n,
        "context_ref_rate": sum(1 for c in checks if c.has_context_reference) / n,
        "bilingual_rate": sum(1 for c in checks if c.bilingual_format) / n,
        "multi_question_rate": sum(1 for c in checks if derived_question_count(c) >= 2) / n,
        "avg_char_length": round(statistics.mean(c.char_length for c in checks)),
    }


def _anti_retrieval_stats(questions: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(questions)
    if n == 0:
        return {"n": 0, "exploitable_rate": 0.0, "applicable_rate": 0.0}
    applicable = 0
    exploitable = 0
    for q in questions:
        ar = q.get("anti_retrieval") or {}
        if ar.get("applicable"):
            applicable += 1
            if ar.get("retrieval_exploitable"):
                exploitable += 1
    return {
        "n": n,
        "applicable_rate": applicable / n,
        "exploitable_rate": exploitable / applicable if applicable else 0.0,
    }


def _research_phase_stats(questions: list[dict[str, Any]]) -> dict[str, int]:
    c: Counter[str] = Counter()
    for q in questions:
        ph = (q.get("metadata") or {}).get("research_phase")
        if ph:
            c[ph] += 1
    return dict(c)


def _question_iteration_stats(questions: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    by_iter: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for q in questions:
        it = int(q.get("iteration") or 0)
        by_iter[it].append(q)
    return {
        it: {
            "count": len(qs),
            "passed": sum(1 for q in qs if q.get("passed")),
            "pass_rate": (
                sum(1 for q in qs if q.get("passed")) / len(qs) if qs else 0.0
            ),
        }
        for it, qs in sorted(by_iter.items())
    }


def compute_paper_stats(batch: PaperBatch, checks: list[AutoCheckResult]) -> dict[str, Any]:
    return {
        "paper_id": batch.paper_id,
        "totals": {
            "generated": batch.total_generated,
            "final": batch.total_final,
            "passed": batch.total_passed,
            "failed": batch.total_failed,
            "elapsed_seconds": batch.elapsed_seconds,
        },
        "by_strategy": _strategy_stats(batch.questions),
        "by_dimension": _dimension_stats(batch.questions),
        "by_iteration": _question_iteration_stats(batch.questions),
        "anti_retrieval": _anti_retrieval_stats(batch.questions),
        "research_phase": _research_phase_stats(batch.questions),
        "auto_checks": _auto_check_summary(checks),
        "dimension_profile": batch.dimension_profile,
    }


def _group_stats(batches: list[PaperBatch]) -> dict[str, dict[str, Any]]:
    by_group: dict[str, list[PaperBatch]] = defaultdict(list)
    for b in batches:
        by_group[b.group].append(b)
    result: dict[str, dict[str, Any]] = {}
    for g, bs in by_group.items():
        gen = sum(b.total_generated for b in bs)
        passed = sum(b.total_passed for b in bs)
        result[g] = {
            "n_papers": len(bs),
            "generated": gen,
            "passed": passed,
            "failed": sum(b.total_failed for b in bs),
            "pass_rate": (passed / gen) if gen else 0.0,
        }
    return result


def compute_global_stats(
    batches: list[PaperBatch],
    all_checks: dict[str, list[AutoCheckResult]],
) -> dict[str, Any]:
    all_q = [q for b in batches for q in b.questions]
    flat_checks = [c for cs in all_checks.values() for c in cs]
    return {
        "n_papers": len(batches),
        "totals": {
            "generated": sum(b.total_generated for b in batches),
            "final": sum(b.total_final for b in batches),
            "passed": sum(b.total_passed for b in batches),
            "failed": sum(b.total_failed for b in batches),
        },
        "by_group": _group_stats(batches),
        "by_strategy": _strategy_stats(all_q),
        "by_dimension": _dimension_stats(all_q),
        "by_iteration": _question_iteration_stats(all_q),
        "anti_retrieval": _anti_retrieval_stats(all_q),
        "research_phase": _research_phase_stats(all_q),
        "auto_checks": _auto_check_summary(flat_checks),
    }


# ───────────────────────── HTML rendering ────────────────────────────────────

CSS = """
* { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei",
               "PingFang SC", sans-serif;
  margin: 0; padding: 0;
  background: #f5f7fa; color: #1f2937;
  font-size: 14px; line-height: 1.55;
}
.topbar {
  position: sticky; top: 0; z-index: 100;
  background: #1f2937; color: #f9fafb;
  padding: 10px 18px; display: flex; align-items: center; gap: 16px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.15);
}
.topbar h1 { margin: 0; font-size: 16px; font-weight: 600; }
.topbar .progress { font-size: 13px; color: #d1d5db; }
.topbar button {
  background: #3b82f6; color: white; border: 0;
  padding: 6px 12px; border-radius: 4px; cursor: pointer;
  font-size: 13px;
}
.topbar button:hover { background: #2563eb; }
.topbar button.warn { background: #d97706; }
.topbar button.warn:hover { background: #b45309; }

.copy-btn {
  margin-left: auto;
  background: #6366f1; color: white; border: 0;
  padding: 3px 10px; border-radius: 4px;
  cursor: pointer; font-size: 11px;
}
.copy-btn:hover { background: #4f46e5; }
.copy-btn.copied { background: #10b981; }

.layout {
  display: grid;
  grid-template-columns: 240px 1fr;
  min-height: calc(100vh - 50px);
}
.sidebar {
  position: sticky; top: 50px;
  height: calc(100vh - 50px);
  overflow-y: auto;
  background: #ffffff;
  border-right: 1px solid #e5e7eb;
  padding: 14px 12px;
}
.sidebar h3 { font-size: 12px; text-transform: uppercase; color: #6b7280; margin: 4px 0 8px; }
.sidebar ul { list-style: none; padding: 0; margin: 0; }
.sidebar li { margin: 2px 0; }
.sidebar a {
  display: block; padding: 6px 8px; border-radius: 4px;
  color: #374151; text-decoration: none;
  font-size: 12px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.sidebar a:hover { background: #f3f4f6; }
.sidebar .pcount { float: right; color: #9ca3af; font-size: 11px; }

.sb-group { margin-bottom: 14px; }
.sb-group-title {
  font-size: 12px;
  font-weight: 600;
  color: #374151;
  background: #eef2ff;
  margin: 6px 0 4px;
  padding: 5px 8px;
  border-radius: 4px;
  cursor: pointer;
  user-select: none;
  display: flex;
  align-items: center;
  gap: 4px;
}
.sb-group-title .caret {
  font-size: 9px;
  color: #6366f1;
  transition: transform 0.15s;
  display: inline-block;
}
.sb-group.collapsed .sb-group-title .caret { transform: rotate(-90deg); }
.sb-group.collapsed .sb-group-list { display: none; }
.sb-group-meta {
  margin-left: auto;
  font-size: 11px;
  color: #6b7280;
  font-weight: 500;
}
.sb-group-list { list-style: none; padding: 0; margin: 0; }

.group-badge {
  display: inline-block;
  margin-left: 8px;
  padding: 2px 8px;
  background: #eef2ff;
  color: #4338ca;
  border-radius: 10px;
  font-size: 11px;
  font-family: ui-monospace, "SF Mono", Consolas, monospace;
  font-weight: 500;
  vertical-align: middle;
}

.main { padding: 20px 24px; max-width: 1200px; }

.global-stats {
  background: #fff; padding: 14px 18px; border-radius: 8px;
  border: 1px solid #e5e7eb; margin-bottom: 18px;
}
.global-stats h2 { margin: 0 0 10px; font-size: 15px; }
.global-stats.collapsed .stats-grid { display: none; }
.global-stats.collapsed h2::after {
  content: " ▶"; font-size: 11px; color: #9ca3af;
}
.global-stats.group-stats {
  background: #f8faff;
  border-left: 4px solid #6366f1;
}
.global-stats.group-stats h2 {
  font-family: ui-monospace, "SF Mono", Consolas, monospace;
  font-size: 13px; color: #4338ca;
}
.stats-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px;
}
.stat-block {
  background: #f9fafb; padding: 10px 12px; border-radius: 6px;
  border: 1px solid #e5e7eb;
}
.stat-block h4 { margin: 0 0 6px; font-size: 12px; color: #6b7280; text-transform: uppercase; }
.stat-block table { width: 100%; font-size: 12px; }
.stat-block td { padding: 2px 4px; }
.stat-block td.num { text-align: right; font-variant-numeric: tabular-nums; }
.stat-block td.label { color: #4b5563; }

.paper-section {
  background: #fff; padding: 16px 20px; border-radius: 8px;
  border: 1px solid #e5e7eb; margin-bottom: 22px;
  display: none;
}
.paper-section.active { display: block; }
body.show-all .paper-section { display: block; }

.sidebar li.current > a {
  background: #e0e7ff;
  color: #3730a3;
  font-weight: 600;
}
.paper-section h2 {
  margin: 0 0 6px; font-size: 16px; color: #111827;
  font-family: ui-monospace, "Cascadia Mono", "SF Mono", Consolas, monospace;
}
.paper-meta { color: #6b7280; font-size: 12px; margin-bottom: 12px; }
.paper-stats-summary {
  display: flex; gap: 16px; flex-wrap: wrap;
  background: #f9fafb; padding: 8px 12px; border-radius: 6px;
  margin-bottom: 14px; font-size: 12px;
}
.paper-stats-summary .item strong { color: #111827; font-size: 13px; }

.question-card {
  border: 1px solid #e5e7eb;
  border-left: 4px solid #d1d5db;
  border-radius: 6px;
  padding: 12px 14px;
  margin: 10px 0;
  background: #ffffff;
  transition: border-color 0.15s;
}
.question-card.reviewed { border-left-color: #10b981; }
.question-card.verdict-pass { border-left-color: #10b981; }
.question-card.verdict-fail { border-left-color: #ef4444; }
.question-card.verdict-pending { border-left-color: #f59e0b; }
.question-card.q-passed { background: #fefefe; }
.question-card.q-failed { background: #fff8f6; }
.question-card.focused { outline: 2px solid #3b82f6; outline-offset: -1px; }

.q-header {
  display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
  font-size: 12px; margin-bottom: 8px;
}
.q-header .qid {
  font-family: ui-monospace, "SF Mono", Consolas, monospace;
  color: #6b7280; font-size: 11px;
}
.q-header .badge {
  padding: 1px 8px; border-radius: 10px; font-size: 11px; font-weight: 600;
}
.badge.pass { background: #d1fae5; color: #065f46; }
.badge.fail { background: #fee2e2; color: #991b1b; }
.badge.iter { background: #e0e7ff; color: #3730a3; }
.badge.strategy { background: #fef3c7; color: #92400e; }
.badge.rewrite { background: #fce7f3; color: #9d174d; }
.badge.score { background: #f3f4f6; color: #111827; }

.verdict-badge.verdict-pass { background: #d1fae5; color: #065f46; display: inline-block; }
.verdict-badge.verdict-fail { background: #fee2e2; color: #991b1b; display: inline-block; }
.verdict-badge.verdict-pending { background: #fef3c7; color: #92400e; display: inline-block; }

.verdict-row { padding: 4px 0 6px; border-bottom: 1px dashed #fde68a; margin-bottom: 4px; }
.verdict-opts label { font-weight: 600; }
.verdict-opts .v-pass { color: #065f46; }
.verdict-opts .v-fail { color: #991b1b; }
.verdict-opts .v-pending { color: #92400e; }
.verdict-clear {
  background: none; border: 1px solid #d1d5db; color: #6b7280;
  padding: 1px 8px; border-radius: 3px; cursor: pointer; font-size: 11px;
  margin-left: 6px;
}
.verdict-clear:hover { background: #f3f4f6; }

.verdict-counters { margin-left: 4px; font-size: 12px; }
.verdict-counters .vc { margin-right: 6px; }

.q-text {
  font-size: 14px; line-height: 1.6;
  background: #fbfbfb; padding: 10px 12px; border-radius: 4px;
  border: 1px solid #f3f4f6;
  white-space: pre-wrap;
  margin: 8px 0;
}

.q-grid {
  display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
  margin: 10px 0;
}
.q-block {
  background: #fafafa; padding: 8px 10px; border-radius: 4px;
  font-size: 12px;
  border: 1px solid #f3f4f6;
}
.q-block h5 { margin: 0 0 6px; font-size: 11px; text-transform: uppercase; color: #6b7280; }
.q-block table { width: 100%; font-size: 12px; }
.q-block td { padding: 2px 4px; }
.q-block td.num { text-align: right; font-variant-numeric: tabular-nums; }
.q-block .pass-dim { color: #065f46; }
.q-block .fail-dim { color: #991b1b; font-weight: 500; }
.q-block .na-dim { color: #9ca3af; font-style: italic; }
.q-block ul { margin: 4px 0 0 16px; padding: 0; }
.q-block li { font-size: 12px; }

.subgraph-nodes li, .subgraph-edges li {
  font-family: ui-monospace, "SF Mono", Consolas, monospace;
  font-size: 11px; line-height: 1.4;
}
.subgraph-nodes .ntext {
  color: #4b5563; font-family: inherit; font-style: italic;
  display: block; padding-left: 14px;
}

.auto-checks-block .flag { font-weight: 600; }
.auto-checks-block .flag.bad { color: #991b1b; }
.auto-checks-block .flag.ok { color: #065f46; }

.review-form {
  background: #fef9e7; padding: 12px 14px; border-radius: 4px;
  margin-top: 12px; border: 1px solid #fde68a;
}
.review-form h5 { margin: 0 0 8px; font-size: 12px; text-transform: uppercase; color: #92400e; }
.review-form .row { display: flex; gap: 14px; align-items: flex-start; margin: 6px 0; flex-wrap: wrap; }
.review-form .row .label { width: 100px; color: #6b7280; font-size: 12px; padding-top: 3px; }
.review-form .opts label {
  margin-right: 12px; font-size: 13px; cursor: pointer;
  user-select: none;
}
.review-form .opts input { margin-right: 3px; vertical-align: middle; }
.review-form textarea {
  width: 100%; min-height: 40px; padding: 6px 8px;
  border: 1px solid #fde68a; border-radius: 4px;
  font-family: inherit; font-size: 13px; resize: vertical;
}

.kbd-hint {
  position: fixed; bottom: 16px; right: 20px;
  background: rgba(31,41,55,0.92); color: #f3f4f6;
  padding: 8px 12px; border-radius: 6px; font-size: 11px;
  font-family: ui-monospace, "SF Mono", Consolas, monospace;
  pointer-events: none; opacity: 0.85;
}
.kbd-hint kbd {
  background: #4b5563; padding: 1px 5px; border-radius: 3px; font-size: 10px;
}
"""

JS = r"""
(function () {
  const STORAGE_KEY = "qa_review_state_v1";

  let QUESTIONS = {};
  try {
    const dataEl = document.getElementById("questions-data");
    if (dataEl) QUESTIONS = JSON.parse(dataEl.textContent);
  } catch (e) {
    console.error("failed to parse embedded question data:", e);
  }

  function fmtScore(x) { return (typeof x === "number") ? x.toFixed(3) : "—"; }
  function fmtPct(x) { return Math.round(x * 100) + "%"; }

  function buildCopyText(q) {
    const sg = q.source_subgraph || {};
    const meta = q.metadata || {};
    const ar = q.anti_retrieval || {};
    const scores = q.scores || {};
    const lines = [];

    lines.push("请帮我评估下面这个学术问题的质量。我无法判断它在该领域是否 trivial，希望你给出意见。");
    lines.push("");
    lines.push("=== 问题文本 ===");
    lines.push(q.text || "");
    lines.push("");

    lines.push("=== 元数据 ===");
    lines.push("来源论文: " + (q._paper_id || "?"));
    lines.push("question_id: " + (q.question_id || ""));
    lines.push("迭代轮次: " + (q.iteration ?? "?"));
    lines.push("采样策略: " + (q.sampling_strategy || "?"));
    lines.push("改写次数: " + (q.rewrite_count ?? 0));
    lines.push("研究阶段: " + (meta.research_phase || "—"));
    lines.push("目标维度: " + ((q.target_dimensions || []).join(", ") || "—"));
    lines.push("是否需要计算验证: " + (meta.requires_computation ? "是" : "否"));
    if (meta.data_source) lines.push("可用数据源: " + meta.data_source);
    lines.push("论文主导维度: " + (meta.dominant_dims || "—"));
    lines.push("");

    lines.push("=== 系统判定结果 ===");
    lines.push("最终通过: " + (q.passed ? "是" : "否") + "  总分: " + fmtScore(q.overall_score));
    const hard = new Set(q.hard_dimensions || []);
    const warn = new Set(q.warning_dimensions || []);
    for (const [dim, s] of Object.entries(scores)) {
      if (!s || typeof s !== "object") continue;
      const tier = hard.has(dim) ? " [hard]" : warn.has(dim) ? " [warn]" : "";
      const mark = !s.applicable ? "—" : s.passed ? "✓" : "✗";
      lines.push("  " + dim + tier + ": " + fmtScore(s.score) + " " + mark
                 + (s.details ? "  (" + s.details + ")" : ""));
    }
    const qspec = q.question_specific_rubric || {};
    if (qspec.status === "evaluated") {
      lines.push("  q_specific: " + fmtScore(qspec.score) + " " + (qspec.passed ? "✓" : "✗"));
    }
    lines.push("");

    lines.push("=== Anti-Retrieval 判定 ===");
    if (ar.applicable === false) {
      lines.push("不适用");
    } else {
      lines.push("可被纯检索利用: " + (ar.retrieval_exploitable ? "是" : "否")
                 + "  分数倍数: " + (ar.score_multiplier ?? 1));
      if (ar.reason) lines.push("理由: " + ar.reason);
    }
    lines.push("");

    lines.push("=== 来源子图 ===");
    lines.push("种子: " + (sg.seed_node || "?")
               + " · 策略: " + (sg.sampling_strategy || "?")
               + " · 深度: " + (sg.depth ?? "?")
               + " · 节点数: " + (sg.node_count ?? "?")
               + " · 边数: " + (sg.edge_count ?? "?"));
    lines.push("出现的维度: " + ((sg.dimensions_present || []).join(", ")));
    lines.push("");
    lines.push("节点:");
    for (const [nid, n] of Object.entries(sg.nodes || {})) {
      const text = (n.text || "").replace(/\s+/g, " ").slice(0, 250);
      lines.push("  • " + nid + " [" + (n.dimension || "?")
                 + ", conf=" + (n.confidence ?? 0).toFixed(2) + "]");
      lines.push("    " + text);
    }
    lines.push("边:");
    for (const e of (sg.edges || [])) {
      lines.push("  • " + e.source + " --[" + e.relation_type
                 + ", " + (e.confidence ?? 0).toFixed(2) + "]--> " + e.target);
    }
    if ((sg.citation_edges || []).length > 0) {
      lines.push("引用: " + sg.citation_edges.length + " 条边 → "
                 + Object.keys(sg.cited_papers || {}).length + " 篇文献");
      const cited = sg.cited_papers || {};
      const entries = Object.entries(cited).slice(0, 8);
      for (const [refId, cp] of entries) {
        lines.push("  • " + refId + ": " + (cp.title || "").slice(0, 100));
      }
    }
    lines.push("");

    lines.push("=== 请评估 ===");
    lines.push("1. 这个问题的清晰度如何？一个领域博士读完是否会产生歧义？");
    lines.push("2. 命名实体（化合物/参数/标识符）是否给了足够的上下文？");
    lines.push("3. 这个问题在该领域是 trivial（教科书/综述能答）还是有研究价值（需要分析这篇论文或做对照实验）？");
    lines.push("4. 你建议如何改进这个问题？");
    return lines.join("\n");
  }

  function copyToClipboard(text, btn) {
    function showCopied() {
      const original = btn.textContent;
      btn.textContent = "✓ Copied";
      btn.classList.add("copied");
      setTimeout(() => {
        btn.textContent = original;
        btn.classList.remove("copied");
      }, 1500);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(showCopied).catch(err => {
        console.error("clipboard write failed:", err);
        fallbackCopy(text, showCopied);
      });
    } else {
      fallbackCopy(text, showCopied);
    }
  }
  function fallbackCopy(text, cb) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); cb(); }
    catch (err) { alert("Copy failed: " + err.message); }
    finally { document.body.removeChild(ta); }
  }

  function loadReviews() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    } catch (e) {
      return {};
    }
  }
  function saveReviews(state) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  }

  const state = loadReviews();

  function getEntry(qid) {
    if (!state[qid]) state[qid] = { verdict: null, s1: null, s2: null, s2_tags: [], s2_other: "", s2_note: "", v1: null, v1_note: "" };
    if (state[qid].verdict === undefined) state[qid].verdict = null;  // migrate legacy entries
    return state[qid];
  }
  function isReviewed(entry) {
    return !!(entry.verdict || entry.s1 || entry.s2 || (entry.s2_tags && entry.s2_tags.length) || entry.v1 || entry.s2_note || entry.v1_note);
  }

  const VERDICT_LABEL = { pass: "✅ 通过", fail: "❌ 不通过", pending: "⏳ 待定" };

  function applyVerdict(card, verdict) {
    card.classList.remove("verdict-pass", "verdict-fail", "verdict-pending");
    if (verdict) card.classList.add("verdict-" + verdict);
    const badge = card.querySelector('[data-role=verdict-badge]');
    if (badge) {
      if (verdict && VERDICT_LABEL[verdict]) {
        badge.textContent = VERDICT_LABEL[verdict];
        badge.className = "badge verdict-badge verdict-" + verdict;
        badge.style.display = "";
      } else {
        badge.style.display = "none";
      }
    }
  }

  function updateProgress() {
    const cards = document.querySelectorAll(".question-card");
    let n = 0, vp = 0, vf = 0, vu = 0;
    cards.forEach(c => {
      const qid = c.dataset.qid;
      const entry = getEntry(qid);
      if (isReviewed(entry)) { n++; c.classList.add("reviewed"); }
      else c.classList.remove("reviewed");
      if (entry.verdict === "pass") vp++;
      else if (entry.verdict === "fail") vf++;
      else if (entry.verdict === "pending") vu++;
    });
    const el = document.getElementById("reviewed-count");
    if (el) el.textContent = n;
    const passEl = document.getElementById("verdict-pass-count");
    const failEl = document.getElementById("verdict-fail-count");
    const pendingEl = document.getElementById("verdict-pending-count");
    if (passEl) passEl.textContent = vp;
    if (failEl) failEl.textContent = vf;
    if (pendingEl) pendingEl.textContent = vu;
    document.querySelectorAll(".sidebar li").forEach(li => {
      const pid = li.dataset.pid;
      if (!pid) return;
      const total = parseInt(li.dataset.total || "0", 10);
      let done = 0;
      document.querySelectorAll(`.paper-section[data-pid="${pid}"] .question-card`).forEach(c => {
        if (isReviewed(getEntry(c.dataset.qid))) done++;
      });
      const cnt = li.querySelector(".pcount");
      if (cnt) cnt.textContent = `${done}/${total}`;
    });
  }

  function bindCard(card) {
    const qid = card.dataset.qid;
    const entry = getEntry(qid);

    // --- verdict radios ---
    applyVerdict(card, entry.verdict);
    card.querySelectorAll("input[type=radio][data-field=verdict]").forEach(inp => {
      inp.checked = entry.verdict === inp.value;
      inp.addEventListener("change", () => {
        entry.verdict = inp.value;
        applyVerdict(card, entry.verdict);
        saveReviews(state); updateProgress();
      });
    });
    const clearBtn = card.querySelector("[data-field=verdict-clear]");
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        entry.verdict = null;
        card.querySelectorAll("input[type=radio][data-field=verdict]").forEach(r => { r.checked = false; });
        applyVerdict(card, null);
        saveReviews(state); updateProgress();
      });
    }

    const copyBtn = card.querySelector(".copy-btn");
    if (copyBtn) {
      copyBtn.addEventListener("click", () => {
        const q = QUESTIONS[qid];
        if (!q) { alert("question data missing for " + qid); return; }
        copyToClipboard(buildCopyText(q), copyBtn);
      });
    }

    card.querySelectorAll("input[type=radio][data-field=s1]").forEach(inp => {
      inp.checked = entry.s1 === inp.value;
      inp.addEventListener("change", () => { entry.s1 = inp.value; saveReviews(state); updateProgress(); });
    });
    card.querySelectorAll("input[type=radio][data-field=s2]").forEach(inp => {
      inp.checked = entry.s2 === inp.value;
      inp.addEventListener("change", () => { entry.s2 = inp.value; saveReviews(state); updateProgress(); });
    });
    card.querySelectorAll("input[type=checkbox][data-field=s2_tag]").forEach(inp => {
      inp.checked = (entry.s2_tags || []).includes(inp.value);
      inp.addEventListener("change", () => {
        const set = new Set(entry.s2_tags || []);
        if (inp.checked) set.add(inp.value); else set.delete(inp.value);
        entry.s2_tags = Array.from(set);
        saveReviews(state); updateProgress();
      });
    });
    card.querySelectorAll("input[type=radio][data-field=v1]").forEach(inp => {
      inp.checked = entry.v1 === inp.value;
      inp.addEventListener("change", () => { entry.v1 = inp.value; saveReviews(state); updateProgress(); });
    });
    const s2other = card.querySelector("input[data-field=s2_other]");
    if (s2other) {
      s2other.value = entry.s2_other || "";
      s2other.addEventListener("input", () => { entry.s2_other = s2other.value; saveReviews(state); updateProgress(); });
    }
    const s2note = card.querySelector("textarea[data-field=s2_note]");
    if (s2note) {
      s2note.value = entry.s2_note || "";
      s2note.addEventListener("input", () => { entry.s2_note = s2note.value; saveReviews(state); updateProgress(); });
    }
    const v1note = card.querySelector("textarea[data-field=v1_note]");
    if (v1note) {
      v1note.value = entry.v1_note || "";
      v1note.addEventListener("input", () => { entry.v1_note = v1note.value; saveReviews(state); updateProgress(); });
    }
  }

  function setupExport() {
    const btn = document.getElementById("export-btn");
    if (!btn) return;
    btn.addEventListener("click", () => {
      const payload = {
        exported_at: new Date().toISOString(),
        reviews: state,
      };
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `qa_reviews_${new Date().toISOString().slice(0,19).replace(/[:T]/g,"-")}.json`;
      a.click();
      URL.revokeObjectURL(url);
    });
  }

  function setupImport() {
    const btn = document.getElementById("import-btn");
    const inp = document.getElementById("import-file");
    if (!btn || !inp) return;
    btn.addEventListener("click", () => inp.click());
    inp.addEventListener("change", () => {
      const f = inp.files[0]; if (!f) return;
      const r = new FileReader();
      r.onload = (e) => {
        try {
          const obj = JSON.parse(e.target.result);
          const incoming = obj.reviews || obj;
          Object.assign(state, incoming);
          saveReviews(state);
          document.querySelectorAll(".question-card").forEach(bindCard);
          updateProgress();
          alert("Imported " + Object.keys(incoming).length + " reviews");
        } catch (err) { alert("Import failed: " + err.message); }
      };
      r.readAsText(f);
    });
  }

  function setupGlobalToggle() {
    const btn = document.getElementById("toggle-global");
    if (!btn) return;
    btn.addEventListener("click", () => {
      // Toggle ALL stats sections (aggregate + per-group) in sync.
      const all = document.querySelectorAll(".global-stats");
      // Use the first section to decide direction (expand if any are collapsed).
      const anyCollapsed = Array.from(all).some(el => el.classList.contains("collapsed"));
      all.forEach(el => el.classList.toggle("collapsed", !anyCollapsed));
    });
    // Per-section toggle: click h2 to collapse just that section.
    document.querySelectorAll(".global-stats > h2").forEach(h => {
      h.style.cursor = "pointer";
      h.addEventListener("click", () => {
        const sec = h.closest(".global-stats");
        if (sec) sec.classList.toggle("collapsed");
      });
    });
  }

  function setupGroupToggle() {
    document.querySelectorAll(".sb-group-title").forEach(h => {
      h.addEventListener("click", () => {
        const grp = h.closest(".sb-group");
        if (grp) grp.classList.toggle("collapsed");
      });
    });
  }

  // Paginate by paper: render only the currently-selected paper's cards
  // (others stay in DOM as display:none -- skipped by layout/paint).
  // Driven by window.location.hash so sidebar anchors "just work".
  function setupPaperPagination() {
    const allSections = Array.from(document.querySelectorAll(".paper-section"));
    if (!allSections.length) return;
    const sidebarItems = Array.from(document.querySelectorAll(".sidebar li[data-pid]"));

    function activate(pid) {
      if (document.body.classList.contains("show-all")) return;
      let found = false;
      allSections.forEach(s => {
        const match = s.dataset.pid === pid;
        s.classList.toggle("active", match);
        if (match) found = true;
      });
      if (!found && allSections[0]) {
        allSections[0].classList.add("active");
        pid = allSections[0].dataset.pid;
      }
      sidebarItems.forEach(li => li.classList.toggle("current", li.dataset.pid === pid));
      // Expand the group containing this paper.
      sidebarItems
        .filter(li => li.dataset.pid === pid)
        .forEach(li => {
          const grp = li.closest(".sb-group");
          if (grp) grp.classList.remove("collapsed");
        });
    }

    function pidFromHash() {
      const h = window.location.hash || "";
      const m = h.match(/^#paper_(.+)$/);
      return m ? decodeURIComponent(m[1]) : null;
    }

    activate(pidFromHash() || allSections[0].dataset.pid);
    window.addEventListener("hashchange", () => activate(pidFromHash()));

    // Topbar "Show all" toggle: render every paper section at once (slow).
    const showAllBtn = document.getElementById("show-all-btn");
    if (showAllBtn) {
      showAllBtn.addEventListener("click", () => {
        const on = document.body.classList.toggle("show-all");
        showAllBtn.textContent = on ? "Single-paper mode" : "Show all papers";
        if (!on) activate(pidFromHash() || allSections[0].dataset.pid);
      });
    }
  }

  function setupKeyboard() {
    let focusIdx = -1;
    function visibleCards() {
      // Only navigate cards inside the active paper section (or all when "show all" is on).
      if (document.body.classList.contains("show-all")) {
        return Array.from(document.querySelectorAll(".question-card"));
      }
      return Array.from(document.querySelectorAll(".paper-section.active .question-card"));
    }
    function focusCard(i) {
      const cards = visibleCards();
      document.querySelectorAll(".question-card.focused").forEach(c => c.classList.remove("focused"));
      if (i < 0 || i >= cards.length) return;
      focusIdx = i;
      cards[i].classList.add("focused");
      cards[i].scrollIntoView({ behavior: "smooth", block: "start" });
    }
    window.addEventListener("hashchange", () => { focusIdx = -1; });
    document.addEventListener("keydown", (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
      const cards = visibleCards();
      if (e.key === "j" || e.key === "J") { focusCard(Math.min(focusIdx + 1, cards.length - 1)); e.preventDefault(); }
      else if (e.key === "k" || e.key === "K") { focusCard(Math.max(focusIdx - 1, 0)); e.preventDefault(); }
      else if (e.key === "c" || e.key === "C") {
        if (focusIdx < 0 || focusIdx >= cards.length) return;
        const card = cards[focusIdx];
        const btn = card.querySelector(".copy-btn");
        if (btn) btn.click();
        e.preventDefault();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".question-card").forEach(bindCard);
    setupExport();
    setupImport();
    setupGlobalToggle();
    setupGroupToggle();
    setupPaperPagination();
    setupKeyboard();
    updateProgress();
  });
})();
"""


def _esc(s: Any) -> str:
    return html.escape(str(s) if s is not None else "")


def _fmt_pct(x: float) -> str:
    return f"{x*100:.0f}%"


def _fmt_score(x: float | None) -> str:
    return f"{x:.3f}" if isinstance(x, (int, float)) else "—"


def _render_stat_block(title: str, rows: list[tuple[str, str]]) -> str:
    rows_html = "".join(
        f'<tr><td class="label">{_esc(k)}</td><td class="num">{_esc(v)}</td></tr>'
        for k, v in rows
    )
    return f"""
      <div class="stat-block">
        <h4>{_esc(title)}</h4>
        <table>{rows_html}</table>
      </div>"""


def _build_stat_blocks(g: dict[str, Any], include_by_group: bool = True) -> list[str]:
    """Compose the 6-7 stat cards. Skip `by_group` when only one group exists
    (e.g. inside per-group stats sections it'd be redundant)."""
    totals = g.get("totals", {})
    blocks: list[str] = []
    blocks.append(_render_stat_block("Totals", [
        ("Papers", g.get("n_papers", 0)),
        ("Generated", totals.get("generated", 0)),
        ("Final", totals.get("final", 0)),
        ("Passed", totals.get("passed", 0)),
        ("Failed", totals.get("failed", 0)),
    ]))

    if include_by_group:
        group_rows: list[tuple[str, str]] = []
        for grp, s in sorted(g.get("by_group", {}).items()):
            group_rows.append((
                f"{grp} ({s['n_papers']}p)",
                f"{s['passed']}/{s['generated']} ({_fmt_pct(s['pass_rate'])})",
            ))
        if group_rows:
            blocks.append(_render_stat_block("By group", group_rows))

    strat_rows: list[tuple[str, str]] = []
    for strat, s in sorted(g.get("by_strategy", {}).items()):
        strat_rows.append((
            f"{strat} ({s['count']})",
            f"pass {_fmt_pct(s['pass_rate'])} · avg {_fmt_score(s['avg_overall'])}",
        ))
    blocks.append(_render_stat_block("By sampling strategy", strat_rows))

    dim_rows: list[tuple[str, str]] = []
    for dim, d in sorted(g.get("by_dimension", {}).items()):
        dim_rows.append((
            f"{dim} (n={d['n']})",
            f"pass {_fmt_pct(d['pass_rate'])} · avg {_fmt_score(d['avg_score'])}",
        ))
    blocks.append(_render_stat_block("By rubric dimension", dim_rows))

    iter_rows: list[tuple[str, str]] = []
    for it, d in g.get("by_iteration", {}).items():
        iter_rows.append((f"iter {it}", f"{d['passed']}/{d['count']} ({_fmt_pct(d['pass_rate'])})"))
    blocks.append(_render_stat_block("By iteration", iter_rows))

    ac = g.get("auto_checks", {})
    blocks.append(_render_stat_block("Auto checks", [
        ("Internal ID leak", _fmt_pct(ac.get("internal_ref_rate", 0))),
        ("Context-dep reference", _fmt_pct(ac.get("context_ref_rate", 0))),
        ("Bilingual format", _fmt_pct(ac.get("bilingual_rate", 0))),
        ("Multi-question (≥2)", _fmt_pct(ac.get("multi_question_rate", 0))),
        ("Avg char length", ac.get("avg_char_length", 0)),
    ]))

    ar = g.get("anti_retrieval", {})
    blocks.append(_render_stat_block("Anti-retrieval", [
        ("Applicable", _fmt_pct(ar.get("applicable_rate", 0))),
        ("Exploitable (of applicable)", _fmt_pct(ar.get("exploitable_rate", 0))),
    ]))

    phase_rows = [(k, str(v)) for k, v in sorted(g.get("research_phase", {}).items(), key=lambda x: -x[1])]
    blocks.append(_render_stat_block("Research phase", phase_rows))

    return blocks


def _render_stats_section(
    title: str,
    g: dict[str, Any],
    *,
    section_id: str,
    include_by_group: bool = True,
    extra_classes: str = "",
) -> str:
    blocks = _build_stat_blocks(g, include_by_group=include_by_group)
    cls = f"global-stats {extra_classes}".strip()
    return f"""
    <section class="{cls}" id="{_esc(section_id)}">
      <h2>{_esc(title)}</h2>
      <div class="stats-grid">{''.join(blocks)}</div>
    </section>
    """


def _render_global_stats(g: dict[str, Any]) -> str:
    blocks = _build_stat_blocks(g, include_by_group=True)
    return f"""
    <section class="global-stats" id="global-stats">
      <h2>📊 Global stats (all groups)</h2>
      <div class="stats-grid">{''.join(blocks)}</div>
    </section>
    """


def _render_paper_stats_summary(stats: dict[str, Any]) -> str:
    t = stats["totals"]
    bs = stats.get("by_strategy", {})
    bd = stats.get("by_dimension", {})
    ar = stats.get("anti_retrieval", {})
    ac = stats.get("auto_checks", {})

    strat_summary = " · ".join(
        f"{s} {bs[s]['passed']}/{bs[s]['count']}"
        for s in sorted(bs)
    )
    bottleneck = min(
        bd.items(), key=lambda kv: kv[1]["avg_score"], default=("—", {"avg_score": 0})
    )

    return f"""
    <div class="paper-stats-summary">
      <div class="item">Total: <strong>{t['generated']}</strong> → final {t['final']}, passed <strong>{t['passed']}</strong></div>
      <div class="item">Strategies: {_esc(strat_summary) or '—'}</div>
      <div class="item">Bottleneck dim: <strong>{_esc(bottleneck[0])}</strong> ({_fmt_score(bottleneck[1].get('avg_score'))})</div>
      <div class="item">AR exploitable: {_fmt_pct(ar.get('exploitable_rate', 0))}</div>
      <div class="item">Multi-Q rate: {_fmt_pct(ac.get('multi_question_rate', 0))}</div>
      <div class="item">Elapsed: {round(t.get('elapsed_seconds') or 0)}s</div>
    </div>
    """


def _render_score_block(q: dict[str, Any]) -> str:
    scores = q.get("scores") or {}
    hard = set(q.get("hard_dimensions") or [])
    warn = set(q.get("warning_dimensions") or [])
    rows: list[str] = []
    for dim, s in scores.items():
        if not isinstance(s, dict):
            continue
        score = s.get("score", 0.0)
        passed = bool(s.get("passed"))
        applicable = s.get("applicable", True)
        details = s.get("details", "")
        if not applicable:
            cls, marker = "na-dim", "—"
        elif passed:
            cls, marker = "pass-dim", "✓"
        else:
            cls, marker = "fail-dim", "✗"
        tier = " [hard]" if dim in hard else (" [warn]" if dim in warn else "")
        rows.append(
            f"<tr><td class='{cls}'>{_esc(dim)}{_esc(tier)}</td>"
            f"<td class='num'>{_fmt_score(score)}</td>"
            f"<td>{marker}</td>"
            f"<td><small>{_esc(details)}</small></td></tr>"
        )
    qspec = q.get("question_specific_rubric") or {}
    if qspec.get("status") == "evaluated":
        rows.append(
            f"<tr><td>{'q_specific'}</td>"
            f"<td class='num'>{_fmt_score(qspec.get('score'))}</td>"
            f"<td>{'✓' if qspec.get('passed') else '✗'}</td>"
            f"<td><small>{_esc(str(qspec.get('items', [{}])[0].get('criterion', ''))[:80])}</small></td></tr>"
        )
    return f"""
    <div class="q-block">
      <h5>Scores  (overall {_fmt_score(q.get('overall_score'))})</h5>
      <table>{''.join(rows)}</table>
    </div>
    """


def _render_anti_retrieval_block(q: dict[str, Any]) -> str:
    ar = q.get("anti_retrieval") or {}
    if not ar.get("applicable"):
        return '<div class="q-block"><h5>Anti-Retrieval</h5><div>not applicable</div></div>'
    exp = ar.get("retrieval_exploitable")
    mult = ar.get("score_multiplier", 1.0)
    reason = ar.get("reason", "")
    return f"""
    <div class="q-block">
      <h5>Anti-Retrieval</h5>
      <div>exploitable: <strong>{'YES' if exp else 'NO'}</strong> · multiplier: {mult}</div>
      <div style="margin-top:4px;color:#4b5563"><small>{_esc(reason)}</small></div>
    </div>
    """


def _render_subgraph_block(q: dict[str, Any]) -> str:
    sg = q.get("source_subgraph") or {}
    nodes = sg.get("nodes") or {}
    edges = sg.get("edges") or []
    cite_edges = sg.get("citation_edges") or []
    cited_papers = sg.get("cited_papers") or {}

    node_items: list[str] = []
    for nid, n in list(nodes.items())[:10]:
        text = (n.get("text") or "")[:200]
        node_items.append(
            f"<li><strong>{_esc(nid)}</strong> "
            f"<small>({_esc(n.get('dimension'))}, conf={n.get('confidence', 0):.2f})</small>"
            f"<span class='ntext'>{_esc(text)}</span></li>"
        )
    edge_items: list[str] = []
    for e in edges[:10]:
        edge_items.append(
            f"<li>{_esc(e.get('source'))} —[{_esc(e.get('relation_type'))}, "
            f"{e.get('confidence', 0):.2f}]→ {_esc(e.get('target'))}</li>"
        )

    cite_summary = f"{len(cite_edges)} edges → {len(cited_papers)} papers"
    cite_detail = ""
    if cited_papers:
        items = []
        for ref_id, cp in list(cited_papers.items())[:6]:
            title = cp.get("title", "")[:80]
            items.append(f"<li><code>{_esc(ref_id)}</code> {_esc(title)}</li>")
        cite_detail = f"<ul>{''.join(items)}</ul>"

    return f"""
    <div class="q-block">
      <h5>Subgraph  seed={_esc(sg.get('seed_node'))} · {_esc(sg.get('sampling_strategy'))}
           · depth={sg.get('depth')} · nodes={sg.get('node_count')} · edges={sg.get('edge_count')}</h5>
      <div><small>dims: {_esc(', '.join(sg.get('dimensions_present') or []))}</small></div>
      <strong>Nodes:</strong>
      <ul class="subgraph-nodes">{''.join(node_items)}</ul>
      <strong>Edges:</strong>
      <ul class="subgraph-edges">{''.join(edge_items)}</ul>
      <strong>Citations:</strong> {_esc(cite_summary)}
      {cite_detail}
    </div>
    """


def _render_auto_checks_block(ac: AutoCheckResult) -> str:
    flag = lambda b, ok="✓", bad="⚠": (
        f"<span class='flag bad'>{bad}</span>" if b else f"<span class='flag ok'>{ok}</span>"
    )
    qcount = derived_question_count(ac)
    return f"""
    <div class="q-block auto-checks-block">
      <h5>Auto checks</h5>
      <table>
        <tr><td>Internal ID leak</td><td>{flag(ac.has_internal_ref)} {_esc(', '.join(ac.internal_refs_found))}</td></tr>
        <tr><td>Context reference</td><td>{flag(ac.has_context_reference)} {_esc(', '.join(ac.context_refs_found))}</td></tr>
        <tr><td>Derived question count</td><td>{qcount} ({ac.question_mark_count} ?, {ac.conditional_clause_count} cond)</td></tr>
        <tr><td>Bilingual format</td><td>{flag(ac.bilingual_format, ok='no', bad='yes')}</td></tr>
        <tr><td>Length</td><td>{ac.char_length} chars · ~{ac.token_estimate} tokens · CJK={ac.cjk_char_count} ASCII-words={ac.ascii_word_count}</td></tr>
      </table>
    </div>
    """


def _render_metadata_block(q: dict[str, Any]) -> str:
    meta = q.get("metadata") or {}
    fields = [
        ("research_phase", meta.get("research_phase", "—")),
        ("target_dims", ", ".join(q.get("target_dimensions") or []) or "—"),
        ("requires_computation", "yes" if meta.get("requires_computation") else "no"),
        ("data_source", meta.get("data_source", "—")),
        ("dominant_dims", meta.get("dominant_dims", "—")),
        ("template_type", meta.get("template_type", "—")),
    ]
    rows = "".join(f"<tr><td>{_esc(k)}</td><td><small>{_esc(v)}</small></td></tr>" for k, v in fields)
    return f"""
    <div class="q-block">
      <h5>Metadata</h5>
      <table>{rows}</table>
    </div>
    """


def _render_review_form(qid: str) -> str:
    return f"""
    <div class="review-form">
      <h5>Your review</h5>
      <div class="row verdict-row">
        <span class="label">整体判断</span>
        <span class="opts verdict-opts">
          <label class="v-pass"><input type="radio" name="verdict_{qid}" data-field="verdict" value="pass"> ✅ 通过</label>
          <label class="v-fail"><input type="radio" name="verdict_{qid}" data-field="verdict" value="fail"> ❌ 不通过</label>
          <label class="v-pending"><input type="radio" name="verdict_{qid}" data-field="verdict" value="pending"> ⏳ 待定</label>
          <button type="button" class="verdict-clear" data-field="verdict-clear" title="清空整体判断">清空</button>
        </span>
      </div>
      <div class="row">
        <span class="label">S1 结构</span>
        <span class="opts">
          <label><input type="radio" name="s1_{qid}" data-field="s1" value="single"> 单一</label>
          <label><input type="radio" name="s1_{qid}" data-field="s1" value="progressive"> 递进</label>
          <label><input type="radio" name="s1_{qid}" data-field="s1" value="parallel"> 并列</label>
        </span>
      </div>
      <div class="row">
        <span class="label">S2 清晰度</span>
        <span class="opts">
          <label><input type="radio" name="s2_{qid}" data-field="s2" value="ok"> OK</label>
          <label><input type="radio" name="s2_{qid}" data-field="s2" value="edge"> 边缘</label>
          <label><input type="radio" name="s2_{qid}" data-field="s2" value="bad"> 有问题</label>
          <label><input type="radio" name="s2_{qid}" data-field="s2" value="unknown"> unknown</label>
        </span>
      </div>
      <div class="row">
        <span class="label">S2 子标签</span>
        <span class="opts">
          <label><input type="checkbox" data-field="s2_tag" value="ambiguous"> 整体歧义</label>
          <label><input type="checkbox" data-field="s2_tag" value="missing_entity_context"> 实体缺上下文</label>
          <label><input type="checkbox" data-field="s2_tag" value="depends_on_source"> 依赖原文设定</label>
          <input type="text" data-field="s2_other" placeholder="其他 (可填)" style="margin-left:6px;flex:1;padding:4px 6px;border:1px solid #fde68a;border-radius:3px;font-size:12px;">
        </span>
      </div>
      <div class="row">
        <span class="label">S2 理由</span>
        <textarea data-field="s2_note" placeholder="(可选) 清晰度判断的理由"></textarea>
      </div>
      <div class="row">
        <span class="label">V1 探究感</span>
        <span class="opts">
          <label><input type="radio" name="v1_{qid}" data-field="v1" value="research"> 研究探究</label>
          <label><input type="radio" name="v1_{qid}" data-field="v1" value="mixed"> 混合</label>
          <label><input type="radio" name="v1_{qid}" data-field="v1" value="textbook"> 教科书</label>
          <label><input type="radio" name="v1_{qid}" data-field="v1" value="unknown"> unknown</label>
        </span>
      </div>
      <div class="row">
        <span class="label">V1 理由</span>
        <textarea data-field="v1_note" placeholder="(可选) 探究感判断的理由"></textarea>
      </div>
    </div>
    """


def _render_question_card(q: dict[str, Any], ac: AutoCheckResult, paper_id: str) -> str:
    qid = q.get("question_id", "")
    passed = q.get("passed")
    status_class = "q-passed" if passed else "q-failed"
    status_badge = '<span class="badge pass">PASS</span>' if passed else '<span class="badge fail">FAIL</span>'
    iter_n = q.get("iteration", "?")
    strategy = q.get("sampling_strategy") or "?"
    rewrite_n = q.get("rewrite_count", 0)
    score = q.get("overall_score", 0.0)
    text = q.get("text") or ""

    rewrite_badge = (
        f'<span class="badge rewrite">rewrite ×{rewrite_n}</span>' if rewrite_n else ""
    )

    return f"""
    <div class="question-card {status_class}" data-qid="{_esc(qid)}" data-paper="{_esc(paper_id)}">
      <div class="q-header">
        <span class="qid">{_esc(qid)}</span>
        {status_badge}
        <span class="badge score">{_fmt_score(score)}</span>
        <span class="badge iter">iter {_esc(iter_n)}</span>
        <span class="badge strategy">{_esc(strategy)}</span>
        {rewrite_badge}
        <span class="badge verdict-badge" data-role="verdict-badge" style="display:none"></span>
        <button class="copy-btn" title="复制问题完整上下文 (快捷键 C)">📋 Copy context</button>
      </div>
      <div class="q-text">{_esc(text)}</div>
      <div class="q-grid">
        {_render_score_block(q)}
        {_render_anti_retrieval_block(q)}
      </div>
      <div class="q-grid">
        {_render_auto_checks_block(ac)}
        {_render_metadata_block(q)}
      </div>
      {_render_subgraph_block(q)}
      {_render_review_form(qid)}
    </div>
    """


def _render_paper_section(
    batch: PaperBatch,
    checks: list[AutoCheckResult],
    stats: dict[str, Any],
) -> str:
    cards = "".join(
        _render_question_card(q, ac, batch.paper_id)
        for q, ac in zip(batch.questions, checks)
    )
    elapsed = batch.elapsed_seconds or 0
    return f"""
    <section class="paper-section" id="paper_{_esc(batch.paper_id)}"
             data-pid="{_esc(batch.paper_id)}" data-group="{_esc(batch.group)}">
      <h2>
        {_esc(batch.paper_id)}
        <span class="group-badge">{_esc(batch.group)}</span>
      </h2>
      <div class="paper-meta">
        elapsed {round(elapsed)}s · questions: gen {batch.total_generated} / final {batch.total_final}
        / passed {batch.total_passed} / failed {batch.total_failed}
      </div>
      {_render_paper_stats_summary(stats)}
      {cards}
    </section>
    """


def _render_sidebar(batches: list[PaperBatch]) -> str:
    by_group: dict[str, list[PaperBatch]] = defaultdict(list)
    for b in batches:
        by_group[b.group].append(b)

    group_blocks: list[str] = []
    for grp in sorted(by_group.keys()):
        items: list[str] = []
        for b in by_group[grp]:
            items.append(
                f'<li data-pid="{_esc(b.paper_id)}" data-total="{len(b.questions)}" '
                f'data-group="{_esc(b.group)}" '
                f'data-passed="{b.total_passed}">'
                f'<a href="#paper_{_esc(b.paper_id)}">'
                f'{_esc(b.paper_id)}<span class="pcount">0/{len(b.questions)}</span></a></li>'
            )
        n_papers = len(by_group[grp])
        n_passed = sum(b.total_passed for b in by_group[grp])
        n_gen = sum(b.total_generated for b in by_group[grp])
        group_blocks.append(
            f'<div class="sb-group" data-group="{_esc(grp)}">'
            f'  <h4 class="sb-group-title">'
            f'    <span class="caret">▼</span> {_esc(grp)} '
            f'    <span class="sb-group-meta">{n_papers}p · {n_passed}/{n_gen}</span>'
            f'  </h4>'
            f'  <ul class="sb-group-list">{"".join(items)}</ul>'
            f'</div>'
        )

    return f"""
    <aside class="sidebar">
      <h3>Papers ({len(batches)})</h3>
      {''.join(group_blocks)}
    </aside>
    """


def _render_per_group_stats(
    batches: list[PaperBatch],
    all_checks: dict[str, list[AutoCheckResult]],
) -> str:
    """One stats section per group, each independently collapsible via a
    section-level toggle button."""
    by_group: dict[str, list[PaperBatch]] = defaultdict(list)
    for b in batches:
        by_group[b.group].append(b)
    sections: list[str] = []
    for grp in sorted(by_group.keys()):
        grp_batches = by_group[grp]
        grp_checks = {b.paper_id: all_checks[b.paper_id] for b in grp_batches}
        grp_stats = compute_global_stats(grp_batches, grp_checks)
        sections.append(
            _render_stats_section(
                f"📂 {grp}",
                grp_stats,
                section_id=f"group-stats-{grp}",
                include_by_group=False,
                extra_classes="group-stats",
            )
        )
    return "".join(sections)


def render_html(
    batches: list[PaperBatch],
    all_checks: dict[str, list[AutoCheckResult]],
    paper_stats: dict[str, dict[str, Any]],
    global_stats: dict[str, Any],
) -> str:
    total_q = sum(len(b.questions) for b in batches)
    sections = "".join(
        _render_paper_section(b, all_checks[b.paper_id], paper_stats[b.paper_id])
        for b in batches
    )
    per_group_stats = _render_per_group_stats(batches, all_checks)

    questions_blob: dict[str, dict[str, Any]] = {}
    for b in batches:
        for q in b.questions:
            qid = q.get("question_id")
            if qid:
                enriched = {**q, "_paper_id": b.paper_id}
                questions_blob[qid] = enriched
    questions_json = json.dumps(questions_blob, ensure_ascii=False)
    questions_json_safe = questions_json.replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>Question Review</title>
<style>{CSS}</style>
</head>
<body>
<header class="topbar">
  <h1>Question Review</h1>
  <div class="progress">
    Reviewed: <span id="reviewed-count">0</span>/<span id="total-count">{total_q}</span>
    <span class="verdict-counters">
      · <span class="vc vc-pass" title="整体判断=通过">✅ <span id="verdict-pass-count">0</span></span>
      <span class="vc vc-fail" title="整体判断=不通过">❌ <span id="verdict-fail-count">0</span></span>
      <span class="vc vc-pending" title="整体判断=待定">⏳ <span id="verdict-pending-count">0</span></span>
    </span>
  </div>
  <button id="export-btn">Export → JSON</button>
  <button id="import-btn" class="warn">Import</button>
  <input type="file" id="import-file" accept="application/json" style="display:none">
  <button id="toggle-global">Toggle Global Stats</button>
  <button id="show-all-btn" title="渲染所有论文（很慢，仅用于全局浏览）">Show all papers</button>
</header>

<div class="layout">
  {_render_sidebar(batches)}
  <main class="main">
    {_render_global_stats(global_stats)}
    {per_group_stats}
    {sections}
  </main>
</div>

<div class="kbd-hint"><kbd>J</kbd>/<kbd>K</kbd> next/prev · <kbd>C</kbd> copy context</div>

<script type="application/json" id="questions-data">{questions_json_safe}</script>
<script>{JS}</script>
</body>
</html>
"""


# ───────────────────────── main entry point ──────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", "-o", type=Path, default=DEFAULT_OUTPUT,
                    help="output HTML path")
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-7s  %(message)s",
        datefmt="%H:%M:%S",
    )

    batches = load_completed_papers()
    logger.info("loaded %d completed papers", len(batches))
    if not batches:
        logger.error("no completed papers found; run batch_generate_questions.py first")
        return 1

    all_checks: dict[str, list[AutoCheckResult]] = {}
    paper_stats: dict[str, dict[str, Any]] = {}
    for b in batches:
        checks = [run_checks(q.get("text") or "") for q in b.questions]
        all_checks[b.paper_id] = checks
        paper_stats[b.paper_id] = compute_paper_stats(b, checks)

    global_stats = compute_global_stats(batches, all_checks)

    html_str = render_html(batches, all_checks, paper_stats, global_stats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html_str, encoding="utf-8")
    logger.info("wrote %s (%d KB)", args.output, len(html_str) // 1024)

    data_dump = {
        "papers": [
            {
                "paper_id": b.paper_id,
                "stats": paper_stats[b.paper_id],
                "auto_checks": [c.to_dict() for c in all_checks[b.paper_id]],
            }
            for b in batches
        ],
        "global": global_stats,
    }
    json_path = args.output.parent / "data" / "stats_dump.json"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(data_dump, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("wrote stats dump → %s", json_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
