"""Common evaluator helpers."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from ..harnessruntime.contracts import DEFAULT_RUBRIC_POLICY, EvalIssue, normalize_rubric_id


REF_RE = re.compile(r"(?<![A-Za-z0-9])(?:ref_\d+|ref[-_][A-Za-z0-9]+|R(?:ef)?\d+)(?![A-Za-z0-9])", re.IGNORECASE)
NODE_RE = re.compile(r"(?<![A-Za-z0-9])(?:node_[A-Za-z0-9_:-]+|(?:claim|evidence|experiment|mechanism|formulation|assumption|boundary|contrast|open)_\d+)(?![A-Za-z0-9_:-])")


def as_rubric_list(rubrics: Any) -> List[Dict[str, Any]]:
    if isinstance(rubrics, Mapping):
        rubrics = rubrics.get("rubrics", [])
    if not isinstance(rubrics, list):
        return []
    return [dict(item) for item in rubrics if isinstance(item, Mapping)]


def rubric_id(rubric: Mapping[str, Any], index: int) -> str:
    return normalize_rubric_id(rubric, index)


def issue(
    validator: str,
    severity: str,
    message: str,
    rubric: Mapping[str, Any] | None = None,
    index: int = 0,
    field: str | None = None,
    **details: Any,
) -> EvalIssue:
    return EvalIssue(
        validator=validator,
        severity=severity,
        message=message,
        rubric_id=rubric_id(rubric, index) if rubric is not None else None,
        field=field,
        details={k: v for k, v in details.items() if v not in (None, [], {})},
    )


def policy_value(policy: Mapping[str, Any] | None, key: str) -> Any:
    if not policy:
        return DEFAULT_RUBRIC_POLICY[key]
    return policy.get(key, DEFAULT_RUBRIC_POLICY[key])


def field_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [str(item) for item in value if str(item)]
    return [str(value)]


def text_blob(rubric: Mapping[str, Any]) -> str:
    fields = ["criterion", "scoring_note", "failure_mode", "evidence_refs", "evidence_nodes"]
    parts: List[str] = []
    for field in fields:
        value = rubric.get(field)
        if isinstance(value, list):
            parts.extend(str(item) for item in value)
        elif value is not None:
            parts.append(str(value))
    return " ".join(parts)


def normalized_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", text.lower())
    stop = {
        "the",
        "response",
        "answer",
        "should",
        "must",
        "and",
        "or",
        "of",
        "to",
        "in",
        "a",
        "an",
        "是否",
        "能够",
        "回答",
    }
    return {token for token in tokens if len(token) > 1 and token not in stop}


def counts_by_field(rubrics: Iterable[Mapping[str, Any]], field: str) -> Counter:
    return Counter(str(rubric.get(field, "")) for rubric in rubrics)
