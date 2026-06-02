"""RC-specific QC validator.

Checks RC rubrics for three properties:

1. Citation   – when rubric discusses external/literature content, it must mandate
                attribution language (明确标注 / must cite / attribute / etc.)
2. Provenance – specific numeric values in RC criteria must state their origin;
                delegated to numeric_provenance_validator at gate level, so here
                we enforce the *source-type vocabulary* is present in the rubric
3. Boundary   – rubric must contain language distinguishing at least one source-type
                pair: source-provided fact / external knowledge / model inference /
                assumption.  Conflating these categories is the core RC failure mode.

Penalty patterns (error-level):
- Fabricated or hidden graph node IDs exposed in user-facing criterion/scoring_note
- Definitive causal claim with no hedge or source (covered by directionality validator
  at gate; here we focus on RC-specific framing)
- Rubric that allows or ignores inference-as-fact without explicit guard language
"""

from __future__ import annotations

import re
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue, text_blob, NODE_RE


# ── 1. Citation mandate ──────────────────────────────────────────────────────
# Fire when rubric DISCUSSES citation/literature but does NOT mandate attribution.

_CITATION_TOPIC = re.compile(
    r"\b(?:cit(?:e|es|ation|ations)|文献|引用|参考文献|literature|reference|来源)\b",
    re.IGNORECASE,
)
_ATTRIBUTION_MANDATE = re.compile(
    r"明确标注|必须.*(?:引用|来源|归因)|注明|归因|标注来源"
    r"|must\s+(?:cite|attribute|reference|note\s+(?:the\s+)?source)"
    r"|attribute|cite\s+(?:the|their|a)\s+source"
    r"|explicitly\s+(?:note|state|attribute)"
    r"|should\s+(?:cite|attribute|reference)",
    re.IGNORECASE,
)

# ── 2. Source-boundary enforcement ───────────────────────────────────────────
# RC rubric should require distinguishing at least one source-type pair.

_BOUNDARY_VOCAB = re.compile(
    r"给定|来自.*(?:材料|prompt|图|文档)|source.{0,8}provid|provided|given\s+(?:data|fact|information)"
    r"|外部知识|external\s+knowledge|graph.?external"
    r"|推断|inference|inferred|model\s+inferenc"
    r"|假设|assumption|假定"
    r"|模型推理|hallucin|编造|fabricat"
    r"|区分.*(?:来源|fact|inference|assumption)|distinguish.*(?:source|fact|inference|assumption)",
    re.IGNORECASE,
)

# ── 3. Node-ID exposure in user-facing fields ─────────────────────────────────
# criterion / scoring_note / failure_mode must not contain raw graph node IDs.

_USER_FACING_FIELDS = ("criterion", "scoring_note", "failure_mode")


def _node_ids_in_text(text: str) -> List[str]:
    return NODE_RE.findall(text)


# ── 4. Inference-as-fact guard ───────────────────────────────────────────────
# Negative RC rubric that penalizes external knowledge use WITHOUT requiring that
# the response distinguish or attribute it — too blunt, closes off valid reasoning.

_INFERENCE_AS_FACT_PENALTY = re.compile(
    r"(?:模型推理|推断|inference|假设|assumption).{0,80}(?:伪装|当作|写成|表述为|呈现为|present\s+as|treat\s+as)\s*(?:事实|已证|confirmed|established\s+fact)",
    re.IGNORECASE,
)
_INFERENCE_GUARD = re.compile(
    r"明确标注|归因|attribute|hedge|注明|标注|explicitly\s+(?:label|note|state|mark)",
    re.IGNORECASE,
)


def validate_rc_rubric(rubrics: Any) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []

    for index, rubric in enumerate(items):
        blob = text_blob(rubric)

        # ── Check 1: citation topic without attribution mandate ──────────────
        if _CITATION_TOPIC.search(blob) and not _ATTRIBUTION_MANDATE.search(blob):
            issues.append(issue(
                "rc_rubric_validator",
                "warning",
                "RC rubric discusses citation/literature but does not mandate attribution language",
                rubric,
                index,
                "criterion",
                repair="Add explicit requirement: 'must cite / 明确标注来源 / explicitly attribute'",
            ))

        # ── Check 2: missing source-boundary vocabulary ───────────────────────
        if not _BOUNDARY_VOCAB.search(blob):
            issues.append(issue(
                "rc_rubric_validator",
                "warning",
                "RC rubric does not enforce source-type boundary (given fact / external / inference / assumption)",
                rubric,
                index,
                "criterion",
                repair="Add language distinguishing at least one source-type pair (e.g. '区分给定事实与模型推理')",
            ))

        # ── Check 3: node ID exposure in user-facing fields ──────────────────
        for field in _USER_FACING_FIELDS:
            text = str(rubric.get(field, ""))
            found = _node_ids_in_text(text)
            if found:
                issues.append(issue(
                    "rc_rubric_validator",
                    "error",
                    "RC rubric exposes internal graph node identifier in user-facing field",
                    rubric,
                    index,
                    field,
                    node_ids=found,
                    repair="Replace node IDs (e.g. assumption_1) with substantive natural-language description",
                ))

        # ── Check 4: inference-as-fact pattern without guard ─────────────────
        if _INFERENCE_AS_FACT_PENALTY.search(blob) and not _INFERENCE_GUARD.search(blob):
            issues.append(issue(
                "rc_rubric_validator",
                "warning",
                "RC rubric penalizes inference-as-fact but lacks an attribution-guard exemption clause",
                rubric,
                index,
                "scoring_note",
                repair="Add guard: 'if response explicitly labels inference/assumption, do not penalize'",
            ))

    return issues
