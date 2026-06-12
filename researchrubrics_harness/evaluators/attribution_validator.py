"""SI/CQ attribution (axis-boundary) validator — gate-side hard backstop.

The SI/CQ acting subsystem (docs/SI_CQ_INTEGRATION_DATAFLOW.md C2) routes
axis-boundary policing primarily through the per-dimension LLM reviewers
(SI/CQ reject_axis_slip / reject_steal_content). This validator is the
**mechanical fallback at the gate**: it re-checks the worker's own altitude
self-tag against the dimension it claims, catching slips the reviewer missed.

Master-safety by construction
-----------------------------
Every check requires the SI/CQ acting altitude self-tag ``[L<k>|锚:<anchor>]``
in ``scoring_note``. The master worker never emits this prefix (verified: 379
master SI/CQ rubrics, 0 tagged), so on passthrough / master runs this validator
fires **zero** issues — it is inert unless the SI/CQ acting pipeline produced
the条. No env gate needed; absence of the tag short-circuits every check.

Band ↔ dimension contract (from CQ_DESIGN §5 / SI_DESIGN §1):
  - CQ lives at the presentation band L6.
  - SI lives at the relation/framework bands L4–L5.
A tag that disagrees with the dimension is the axis-slip signal:
  - CQ tagged ≠ L6      → suspect slip toward content/relation.
  - SI tagged  = L6     → suspect slip toward CQ (presentation).
  - SI tagged  ≤ L2     → suspect EC single-point shell.
  - SI L4/L5 without the relation invariant line → suspect single-point shell.

All findings are **warnings** (heuristic backstop, the reviewer is primary;
SI/CQ acting条 are frozen so an error here could only fail an otherwise-clean
run without being repairable).
"""

from __future__ import annotations

import re
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue

_BRANCH_DIMS = frozenset({"SI", "CQ"})

# Altitude self-tag at the start of scoring_note, e.g. "[L6|锚:版面配对]" /
# "[L5|锚:因果链]". Tolerant of fullwidth bar/colon and surrounding spaces.
_LTAG_RE = re.compile(r"\[\s*L(\d)\s*[|｜]\s*锚\s*[:：]\s*([^\]]*)\]")

# SI relation invariant line the acting worker must self-embed (SI §5 纪律3).
_SI_RELATION_INVARIANT_RE = re.compile(
    r"关系不变式|单点.{0,12}(?:没连|连错|关系).{0,12}仍.{0,4}(?:判)?失败|单点全对.{0,16}失败",
)

# Relation-type anchor vocabulary expected in a genuine SI criterion/anchor.
_SI_RELATION_VOCAB = re.compile(
    r"因果|相关|关系|链|张力|取舍|权衡|必要|充分|排除|整合|桥接|跨尺度|反事实|对照|机制|框架|综合",
)


def _parse_ltag(scoring_note: str) -> tuple[int, str] | None:
    """Return (band_level, anchor_text) if an altitude self-tag is present."""
    match = _LTAG_RE.search(scoring_note)
    if not match:
        return None
    try:
        return int(match.group(1)), match.group(2).strip()
    except ValueError:  # pragma: no cover - regex guarantees a digit
        return None


def validate_attribution(rubrics: Any) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []

    for index, rubric in enumerate(items):
        dim = str(rubric.get("dimension_code", "")).strip().upper()
        if dim not in _BRANCH_DIMS:
            continue
        scoring_note = str(rubric.get("scoring_note", ""))
        parsed = _parse_ltag(scoring_note)
        if parsed is None:
            # No acting self-tag → passthrough/master条; validator stays inert.
            continue
        band, anchor = parsed

        if dim == "CQ":
            # CQ contract: presentation band L6 only.
            if band != 6:
                issues.append(issue(
                    "attribution_validator",
                    "warning",
                    f"CQ rubric self-tagged at L{band} (expected presentation band L6) "
                    "— suspect axis slip toward content/relation",
                    rubric,
                    index,
                    "scoring_note",
                    self_tag_band=band,
                    anchor=anchor,
                    repair="Re-anchor on a presentation behavior (版面/校准/术语/可读/编排) or return to EC/SI",
                ))
            continue

        # dim == "SI": relation/framework bands L4-L5.
        if band == 6:
            issues.append(issue(
                "attribution_validator",
                "warning",
                "SI rubric self-tagged at presentation band L6 — suspect axis slip to CQ",
                rubric,
                index,
                "scoring_note",
                self_tag_band=band,
                anchor=anchor,
                repair="If it judges presentation, route to CQ; SI must judge a point-to-point relation",
            ))
            continue
        if band <= 2:
            issues.append(issue(
                "attribution_validator",
                "warning",
                f"SI rubric self-tagged at single-point band L{band} — suspect EC single-point shell",
                rubric,
                index,
                "scoring_note",
                self_tag_band=band,
                anchor=anchor,
                repair="SI must name ≥2 points + a relation; a single-point judgment belongs to EC",
            ))
            continue
        # band in {3,4,5}: genuine relation territory — enforce the invariant line.
        blob = f"{scoring_note} {rubric.get('criterion', '')}"
        if not _SI_RELATION_INVARIANT_RE.search(scoring_note) and not _SI_RELATION_VOCAB.search(blob):
            issues.append(issue(
                "attribution_validator",
                "warning",
                f"SI rubric (L{band}) lacks a relation invariant / relation-type anchor "
                "— suspect single-point shell wearing a synthesis label",
                rubric,
                index,
                "scoring_note",
                self_tag_band=band,
                anchor=anchor,
                repair="Add the relation invariant line '单点全对但点间连错时仍判失败,因为___' or name the relation type",
            ))

    return issues
