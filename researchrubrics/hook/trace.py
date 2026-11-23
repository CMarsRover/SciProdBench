"""Hook and trace utilities for reproducible rubric generation runs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Optional

from ..harnessruntime.contracts import JsonDict, utc_now_iso


HOOK_EVENTS = {
    "on_task_loaded",
    "on_context_built",
    "on_prompt_built",
    "on_plan_created",
    "on_task_analysis_created",
    "on_tool_decision",
    "on_candidate_generated",
    "on_tool_called",
    "on_critique_created",
    "on_candidate_aggregated",
    "on_repair_applied",
    "on_repair_skipped",
    "on_finalized",
    "on_eval_completed",
    "on_memory_write_requested",
    "on_skill_proposed",
    "on_skill_promoted",
    "on_error",

    "on_self_evolve_applied",
    "on_self_evolve_no_improvement",
    "on_self_evolve_error",
    "on_self_evolve_complete",

    "on_qc_dimension_checked",
    "on_qc_post_gen_checked",
    "on_qc_final_checked",

    "on_si_cq_branch",
    "on_cq_reviewed",
    "on_cq_stabilized",
    "on_cq_converged",

    "on_si_framework_derived",
    "on_si_worker_generated",
    "on_si_stabilized",
    "on_si_reviewed",
    "on_si_converged",
    "on_m_other_pool_collected",
}


def stable_json_hash(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class TraceWriter:
    """Write event JSONL plus hashed artifacts for every harness step."""

    def __init__(self, run_dir: str | Path, require_artifact_hashes: bool = True):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.run_dir / "events.jsonl"
        self.require_artifact_hashes = require_artifact_hashes

    @classmethod
    def for_run(
        cls,
        run_id: str,
        *,
        harness_root: str | Path | None = None,
        traces_root: str | Path | None = None,
        require_artifact_hashes: bool = True,
    ) -> "TraceWriter":
        """Create a writer at {traces_root}/{run_id}.

        When ``traces_root`` is given the run is written directly under it;
        otherwise it defaults to ``{harness_root}/traces/runs`` per the manifest.
        """

        if traces_root is not None:
            base = Path(traces_root)
        else:
            root = Path(harness_root) if harness_root is not None else Path(__file__).resolve().parents[1]
            base = root / "traces" / "runs"
        return cls(base / run_id, require_artifact_hashes=require_artifact_hashes)

    def write_event(
        self,
        event: str,
        payload: Mapping[str, Any],
        *,
        actor: str = "harness",
        artifact_name: Optional[str] = None,
    ) -> JsonDict:
        if event not in HOOK_EVENTS:
            raise ValueError(f"Unknown hook event: {event}")

        artifact_hash = stable_json_hash(payload)
        record: JsonDict = {
            "timestamp": utc_now_iso(),
            "event": event,
            "actor": actor,
            "payload": dict(payload),
            "artifact_hash": artifact_hash,
        }
        if self.require_artifact_hashes and not artifact_hash:
            raise ValueError("Trace policy requires artifact hashes")

        if artifact_name:
            artifact_path = self.run_dir / artifact_name
            artifact_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            record["artifact_path"] = str(artifact_path)

        with self.events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
