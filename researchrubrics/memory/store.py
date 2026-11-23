"""Run memory and gated long-term memory writes."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping

from ..harnessruntime.contracts import EvalReport, utc_now_iso


ALLOWED_MEMORY_TYPES = {
    "validated_pattern",
    "failure_mode",
    "repair_strategy",
    "domain_specific_rubric_pattern",
}

DISALLOWED_MEMORY_TYPES = {
    "unvalidated_skill",
    "task_private_answer_key",
    "hidden_reference_mapping",
    "unreviewed_prompt_change",
}


@dataclass
class RunMemory:
    """Short-term memory scoped to a single run."""

    run_id: str
    notes: List[Dict[str, Any]] = field(default_factory=list)

    def add(self, kind: str, content: str, **metadata: Any) -> Dict[str, Any]:
        record = {"run_id": self.run_id, "kind": kind, "content": content, "metadata": metadata, "timestamp": utc_now_iso()}
        self.notes.append(record)
        return record


class SkillMemoryStore:
    """Append-only store for eval-gated reusable lessons."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def request_write(self, memory_type: str, payload: Mapping[str, Any], eval_report: EvalReport) -> Dict[str, Any]:
        if memory_type in DISALLOWED_MEMORY_TYPES:
            return {"accepted": False, "reason": "memory_type_disallowed"}
        if memory_type not in ALLOWED_MEMORY_TYPES:
            return {"accepted": False, "reason": "memory_type_unknown"}
        if eval_report.degraded:
            return {"accepted": False, "reason": "eval_report_degraded_repair_skipped", "eval_metrics": eval_report.metrics}
        if not eval_report.passed:
            return {"accepted": False, "reason": "eval_gate_failed", "eval_metrics": eval_report.metrics}

        record = {
            "timestamp": utc_now_iso(),
            "memory_type": memory_type,
            "payload": dict(payload),
            "eval_metrics": eval_report.metrics,
        }
        path = self.root / f"{memory_type}.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return {"accepted": True, "path": str(path), "record": record}
