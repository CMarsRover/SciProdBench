"""SI/CQ attribution (axis-boundary) validator — gate-side hard backstop."""


from __future__ import annotations

import re
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue

_BRANCH_DIMS = frozenset({"SI", "CQ"})


_LTAG_RE = re.compile(r"\[\s*L(\d)\s*[|｜]\s*锚\s*[:：]\s*([^\]]*)\]")


_SI_RELATION_INVARIANT_RE = re.compile(
    r"关系不变式|单点.{0,12}(?:没连|连错|关系).{0,12}仍.{0,4}(?:判)?失败|单点全对.{0,16}失败",
)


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
    except ValueError:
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

            continue
        band, anchor = parsed

        if dim == "CQ":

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
