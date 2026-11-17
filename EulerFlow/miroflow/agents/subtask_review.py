# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Independent review of a worker submission, run by the framework inside dispatch.

The coordinator interprets the task, splits it into requirements, decides which
evidence to look at and judges the result — four roles in one context, which in
practice reviews towards "the review step is done". This module takes the last
two away from it:

  worker finishes
    → mechanical file check            (subtask_contract; miss → back to the worker)
    → reviewer agent, fresh context    (this module; blocking findings → back to
                                        the same worker, verbatim)
    → after a fix: reviewer re-checks its own findings
    → coordinator receives the worker report + the reviewer's conclusion

The coordinator is not on that path: it neither writes the reviewer's brief nor
relays its findings. The brief is assembled here from sources the coordinator
does not control:

  original task              the framework's copy of the task statement
  work breakdown             every plan item with its status and, once dispatched,
                             its worker and declared deliverables — so a requirement
                             that belongs to another item is not held against this one
  coordinator requirements   the subtask contract — presented as a plan to audit
                             for sufficiency, not as the specification
  delivery                   a snapshot frozen when the worker finished
  execution records          copied into the snapshot from the tool layer's logs
  worker report              presented as claims to verify, to be read last

A blocking finding must quote the task clause it rests on. A quote that does
not occur in the task text is demoted to a note, so only findings anchored in
the task itself reach the worker.

Configuration (on the delegating agent, next to ``subtask_contract``):
  subtask_review:
    agent: ${reviewer}            # any agent config; give it its own llm block
    workers: [compute-worker]     # submissions to review (empty = every worker)
    rounds: 1                     # reviewer-driven fix rounds per submission
    dirs: [/app/results, /app/coding, /app/logs/exec]   # what a snapshot holds
    snapshot_root: /tmp/eulerflow_review                # outside the scored tree
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import uuid
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Callable

from miroflow.agents.context import AgentContext
from miroflow.agents.subtask_contract import SubtaskContract, harbor_exec
from miroflow.llm.base import QuotaExhaustedError

MANIFEST = "MANIFEST.sha256"


@dataclass
class ReviewConfig:
    agent: Any
    workers: list[str] = field(default_factory=list)
    rounds: int = 1
    dirs: list[str] = field(default_factory=list)
    snapshot_root: str = "/tmp/eulerflow_review"
    # Also review a worker that was stopped at its turn limit, when every
    # deliverable is there. Off: such a submission goes to the coordinator unreviewed.
    on_turn_limit: bool = False

    @classmethod
    def from_cfg(cls, cfg: Any) -> "ReviewConfig | None":
        """None when the delegating agent has no ``subtask_review`` block, or it is switched off."""
        if cfg is None or cfg.get("agent") is None or not cfg.get("enabled", True):
            return None
        return cls(
            agent=cfg.get("agent"),
            workers=[str(w) for w in (cfg.get("workers", None) or [])],
            rounds=int(cfg.get("rounds", 1)),
            dirs=[str(d) for d in (cfg.get("dirs", None) or [])],
            snapshot_root=str(cfg.get("snapshot_root", "/tmp/eulerflow_review")),
            on_turn_limit=bool(cfg.get("on_turn_limit", False)),
        )

    def applies_to(self, server_name: str) -> bool:
        return not self.workers or server_name in self.workers


# ── Delivery snapshot ─────────────────────────────────────────────────────────

@dataclass
class Snapshot:
    path: str
    manifest: dict[str, str]  # relative file path -> sha256

    def changed_since(self, previous: "Snapshot | None") -> list[str]:
        if previous is None:
            return []
        return sorted(
            p for p in set(self.manifest) | set(previous.manifest)
            if self.manifest.get(p) != previous.manifest.get(p)
        )


def _parse_manifest(text: str) -> dict[str, str]:
    manifest = {}
    for line in text.splitlines():
        digest, _, name = line.strip().partition("  ")
        if digest and name:
            manifest[name.removeprefix("./")] = digest
    return manifest


def _snapshot_local(dirs: list[str], dest: str) -> Snapshot:
    root = Path(dest)
    root.mkdir(parents=True, exist_ok=True)
    for d in dirs:
        if Path(d).is_dir():
            shutil.copytree(d, root / Path(d).name, dirs_exist_ok=True)
    manifest = {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*")) if p.is_file() and p.name != MANIFEST
    }
    (root / MANIFEST).write_text("".join(f"{h}  {n}\n" for n, h in manifest.items()))
    return Snapshot(dest, manifest)


def _snapshot_harbor(dirs: list[str], dest: str) -> Snapshot | None:
    script = (
        'dest="$1"; shift; mkdir -p "$dest" || exit 1; '
        'for d in "$@"; do [ -e "$d" ] && cp -a "$d" "$dest"/; done; '
        f'cd "$dest" && find . -type f ! -name {MANIFEST} -exec sha256sum {{}} + > {MANIFEST}; cat {MANIFEST}'
    )
    done = harbor_exec(["sh", "-c", script, "sh", dest, *dirs])
    if done is None or done[0] != 0:
        return None
    return Snapshot(dest, _parse_manifest(done[1]))


async def take_snapshot(config: ReviewConfig, check: str, label: str) -> Snapshot | None:
    """Freeze the delivery; None when the sandbox cannot be reached."""
    dest = f"{config.snapshot_root.rstrip('/')}/{re.sub(r'[^0-9A-Za-z_.-]', '_', label)}-{uuid.uuid4().hex[:6]}"
    if check == "local":
        return await asyncio.to_thread(_snapshot_local, config.dirs, dest)
    if check == "harbor":
        return await asyncio.to_thread(_snapshot_harbor, config.dirs, dest)
    return None


# ── Findings ──────────────────────────────────────────────────────────────────

def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def clause_in_task(clause: str, task: str) -> bool:
    """True when ``clause`` is (near-)verbatim task text, ignoring whitespace."""
    needle, haystack = _norm(clause), _norm(task)
    if len(needle) < 6:
        return False
    if needle in haystack:
        return True
    match = SequenceMatcher(None, needle, haystack, autojunk=False).find_longest_match(
        0, len(needle), 0, len(haystack)
    )
    return match.size >= max(8, 0.6 * len(needle))


@dataclass
class ReviewOutcome:
    status: str  # pass | revise | error
    blocking: list[dict] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)
    req_gaps: list[str] = field(default_factory=list)
    snapshot: Snapshot | None = None
    runs: int = 1
    fix_rounds: int = 0
    detail: str = ""
    raw: str = ""  # the reviewer's own words, kept when they could not be parsed

    @staticmethod
    def _line(finding: dict) -> str:
        parts = [f"[{finding.get('id', '?')}] {finding.get('problem', '')}".strip()]
        for key, label in (("task_clause", "task says"), ("evidence", "evidence"), ("fix", "expected")):
            if finding.get(key):
                parts.append(f"{label}: {finding[key]}")
        return "\n  ".join(parts)

    def followup(self) -> str:
        """What the worker receives: the blocking findings, verbatim, nothing else."""
        return (
            "Independent review of your submission (by a reviewer that inspected a frozen "
            "copy of your files; the orchestrator has not edited this list). These "
            "findings block acceptance:\n\n"
            + "\n\n".join(f"- {self._line(f)}" for f in self.blocking)
            + "\n\nFix each one in your deliverables, at the same paths. Then give your "
            "final report again, stating per finding id what you changed, or why it "
            "cannot be fixed. Your files will be re-checked against this list."
        )

    def summary_lines(self) -> list[str]:
        head = f"independent_review: {self.status} ({self.runs} review run(s), {self.fix_rounds} fix round(s))"
        lines = [head]
        if self.status == "error":
            lines.append(f"review_error: {self.detail} — judge this submission yourself")
        if self.blocking:
            lines.append("unresolved blocking findings (already sent to the worker, verbatim):")
            lines += [f"- {self._line(f)}" for f in self.blocking]
        return lines

    def notes_text(self) -> str:
        if self.status == "error" and self.raw:
            # Never drop a review because of its formatting: hand it over as written.
            return (
                "[review_unparsed] (the independent reviewer's conclusion, verbatim; the "
                "framework could not read its structure, so nothing was sent to the worker)\n"
                + self.raw.strip()
                + "\n[/review_unparsed]"
            )
        if not self.notes and not self.req_gaps:
            return ""
        lines = ["[review_notes] (non-blocking; from the independent reviewer)"]
        lines += [f"- {self._line(f)}" for f in self.notes]
        if self.req_gaps:
            lines.append(
                "Task requirements the reviewer found covered by no plan item, or left out of "
                "this item's requirements (yours to assign — they were not sent to the worker "
                "unless listed as blocking above):"
            )
            lines += [f"- {g}" for g in self.req_gaps]
        lines.append("[/review_notes]")
        return "\n".join(lines)

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "blocking": self.blocking,
            "notes": self.notes,
            "req_gaps": self.req_gaps,
            "runs": self.runs,
            "fix_rounds": self.fix_rounds,
            "snapshot": self.snapshot.path if self.snapshot else None,
        }


_FIELDS = ("id", "severity", "task_clause", "evidence", "problem", "fix")
_NEXT_KEY = r'"(?:' + "|".join(_FIELDS) + r')"\s*:'


def _unescape(value: str) -> str:
    return value.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\").strip()


def _read_tagged(body: str) -> tuple[list[dict], list[str]] | None:
    """The documented format: <finding id= severity=> with one tag per field."""
    found = re.findall(r"<finding\b([^>]*)>(.*?)</finding>", body, re.S)
    gaps = [g.strip() for g in re.findall(r"<req_gap>(.*?)</req_gap>", body, re.S) if g.strip()]
    if not found and not gaps and "<findings/>" not in body and "<no_findings/>" not in body:
        return None
    findings = []
    for attrs, inner in found:
        finding = dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', attrs))
        for key in _FIELDS[2:]:
            match = re.search(rf"<{key}>(.*?)</{key}>", inner, re.S)
            if match:
                finding[key] = match.group(1).strip()
        findings.append(finding)
    return findings, gaps


def _read_json(body: str) -> tuple[list[dict], list[str]] | None:
    try:
        data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", body.strip()))
        findings = data.get("findings") or []
        assert isinstance(findings, list)
        return [f for f in findings if isinstance(f, dict)], [str(g) for g in (data.get("req_gaps") or [])]
    except Exception:  # noqa: BLE001
        return None


def _read_json_leniently(body: str) -> tuple[list[dict], list[str]] | None:
    """JSON whose strings contain unescaped quotes (reviewers quote task text
    verbatim, quotation marks included). Fields are cut at the next known key
    instead of at the next quote."""
    head, _, tail = body.partition('"req_gaps"')
    findings = []
    for chunk in re.split(r'(?="id"\s*:)', head)[1:]:
        finding = {}
        for key in _FIELDS:
            match = re.search(
                rf'"{key}"\s*:\s*"(.*?)"\s*(?:,\s*{_NEXT_KEY}|\}}\s*[,\]]|\}}\s*$)', chunk, re.S
            )
            if match:
                finding[key] = _unescape(match.group(1))
        if finding.get("problem") or finding.get("task_clause"):
            findings.append(finding)
    gaps = [
        _unescape(g)
        for g in re.findall(r'"(.*?)"\s*(?:,\s*(?=")|\])', tail.partition("[")[2], re.S)
        if g.strip()
    ]
    if not findings and not gaps:
        return None
    return findings, gaps


def parse_review(text: str, task: str) -> ReviewOutcome:
    """Read the reviewer's <review> block and anchor its findings in the task."""
    blocks = re.findall(r"<review>\s*(.*?)\s*</review>", text or "", re.S)
    if not blocks:
        return ReviewOutcome("error", detail="reviewer output had no <review> block")
    parsed = _read_tagged(blocks[-1]) or _read_json(blocks[-1]) or _read_json_leniently(blocks[-1])
    if parsed is None:
        return ReviewOutcome("error", detail="the reviewer's <review> block could not be parsed")
    findings, req_gaps = parsed

    outcome = ReviewOutcome("pass", req_gaps=req_gaps)
    for n, finding in enumerate(findings):
        finding = {k: str(v) for k, v in finding.items() if v not in (None, "")}
        finding.setdefault("id", f"F{n + 1}")
        if finding.get("severity", "").lower() != "blocking":
            outcome.notes.append(finding)
        elif not finding.get("evidence"):
            outcome.notes.append({**finding, "demoted": "no evidence given"})
        elif not clause_in_task(finding.get("task_clause", ""), task):
            outcome.notes.append({**finding, "demoted": "quoted clause not found in the task text"})
        else:
            outcome.blocking.append(finding)
    if outcome.blocking:
        outcome.status = "revise"
    return outcome


# ── The reviewer's brief ──────────────────────────────────────────────────────

def render_breakdown(plan_items: list[dict], ledger: dict, current_item_id: str) -> str:
    """The whole plan as the reviewer sees it: who owns what.

    ``plan_items``: top-level items of the plan file. ``ledger``: plan item id ->
    contracts dispatched for it so far (worker, declared deliverables).
    """
    if not plan_items:
        return ""
    lines = []
    for item in plan_items:
        item_id = str(item.get("id"))
        mark = "  ← THE ITEM UNDER REVIEW" if item_id == current_item_id else ""
        lines.append(f"- item {item_id} [{item.get('status', '?')}]{mark}: {item.get('description', '')}")
        contracts = ledger.get(item_id) or []
        if item_id == current_item_id:
            continue  # its contract is given in full in the next section
        if not contracts:
            lines.append("    not dispatched yet — its work is not expected to exist in this delivery")
        for entry in contracts:
            owned = ", ".join(entry.get("deliverables") or []) or "(none: the result is the worker's report)"
            lines.append(f"    done by {entry.get('server_name', '?')}; declared deliverables: {owned}")
    return "\n".join(lines)


def build_brief(
    task: str, contract: SubtaskContract, server_name: str, report: str,
    snapshot: Snapshot | None, config: ReviewConfig, previous: ReviewOutcome | None,
    breakdown: str = "",
) -> str:
    parts = [
        f"# Independent review: plan item {contract.plan_item_id}, submitted by {server_name}",
        "## 1. Original task (the framework's copy — the only specification)\n\n"
        "<original_task>\n" + (task or "(not available)") + "\n</original_task>",
        "## 2. Work breakdown (how the orchestrator split the task across plan items)\n\n"
        + (
            f"You are reviewing item {contract.plan_item_id} only. The other items are done by "
            "other worker calls, before or after this one; the final report is written by the "
            "orchestrator after all items. Files of other items are in the snapshot too.\n\n"
            + breakdown
            if breakdown
            else "(not available — treat every task requirement on this item's subject as in scope)"
        ),
        "## 3. The orchestrator's requirements for this item (a plan to audit, NOT the specification)\n\n"
        + "<orchestrator_subtask>\n" + contract.subtask + "\n</orchestrator_subtask>"
        + "\n\nDeclared deliverables:\n" + ("\n".join(f"- {p}" for p in contract.deliverables) or "- (none)")
        + "\n\nDeclared acceptance criteria:\n" + ("\n".join(f"- {a}" for a in contract.acceptance) or "- (none)"),
    ]
    if snapshot is not None:
        copied = ", ".join(f"{d} → {snapshot.path}/{Path(d).name}" for d in config.dirs)
        parts.append(
            "## 4. Delivery snapshot and execution records\n\n"
            f"The delivery was frozen when the worker finished: {copied}. "
            f"{snapshot.path}/{MANIFEST} lists every file with its sha256 ({len(snapshot.manifest)} files). "
            "Review the snapshot, not the live directories, and write only inside "
            f"{snapshot.path}/scratch — never under the live paths."
            + (f"\n\nsandbox_id={contract.sandbox_id}" if contract.sandbox_id else "")
        )
    else:
        parts.append(
            "## 4. Delivery\n\nNo snapshot could be taken; inspect the live deliverables read-only."
            + (f"\n\nsandbox_id={contract.sandbox_id}" if contract.sandbox_id else "")
        )
    parts.append(
        "## 5. Worker report (claims to verify — read this last)\n\n"
        "<worker_report>\n" + (report or "(empty)") + "\n</worker_report>"
    )
    if previous is not None:
        changed = snapshot.changed_since(previous.snapshot) if snapshot else []
        parts.append(
            "## 6. Re-review after a fix round\n\n"
            "You (the reviewer) previously raised these blocking findings and the worker was "
            "asked to fix them:\n\n"
            + "\n\n".join(f"- {ReviewOutcome._line(f)}" for f in previous.blocking)
            + "\n\nFiles changed since the previous snapshot:\n"
            + ("\n".join(f"- {p}" for p in changed) or "- (none)")
            + "\n\nDecide for each finding whether it is now resolved, by inspecting the new "
            "snapshot. Keep unresolved ones as blocking with their original id. Check the "
            "changed files for regressions. Do not start a new full audit."
        )
    return "\n\n".join(parts)


_REFORMAT = (
    "Your review could not be read: the final <review> block is missing or malformed. "
    "Do not call any tool and do not change your conclusions. Reply with the <review> "
    "block only, in exactly the tagged form from your instructions — one <finding id=... "
    "severity=...> element per finding with <task_clause>, <evidence>, <problem> and <fix> "
    "inside, one <req_gap> per gap, or <review><no_findings/></review>."
)


async def run_review(
    make_reviewer: Callable[[], Any], config: ReviewConfig, check: str, task: str,
    contract: SubtaskContract, server_name: str, report: str, previous: ReviewOutcome | None,
    breakdown: str = "", snapshot: Snapshot | None = None,
) -> ReviewOutcome:
    """One reviewer run over a frozen delivery. Never raises except for quota exhaustion.

    ``snapshot``: an already frozen delivery to review (replaying a past run);
    by default the delivery is frozen now.
    """
    try:
        if snapshot is None:
            snapshot = await take_snapshot(config, check, f"item{contract.plan_item_id}-{server_name}")
        brief = build_brief(task, contract, server_name, report, snapshot, config, previous, breakdown)
        reviewer = make_reviewer()
        result = await reviewer.run_as_mcp_tool(AgentContext(task_description=brief), return_ctx_key="summary")
        text = result.get("result", "") if isinstance(result, dict) else ""
        outcome = parse_review(text, task)
        history = (getattr(reviewer, "last_run_ctx", None) or {}).get("message_history")
        if outcome.status == "error" and history:
            # The findings exist, only their packaging failed: ask the same reviewer
            # (same conversation) to re-emit the block instead of losing the review.
            repair = make_reviewer()
            result = await repair.run_as_mcp_tool(
                AgentContext(
                    task_description=brief,
                    message_history=history + [{"role": "user", "content": _REFORMAT}],
                    system_prompt=getattr(reviewer, "last_system_prompt", "") or "",
                ),
                return_ctx_key="summary",
            )
            outcome = parse_review(result.get("result", "") if isinstance(result, dict) else "", task)
        if outcome.status == "error":
            outcome.raw = text
        outcome.snapshot = snapshot
    except QuotaExhaustedError:
        raise
    except Exception as exc:  # noqa: BLE001 — a broken review must not cost the worker's result
        outcome = ReviewOutcome("error", detail=f"{type(exc).__name__}: {str(exc)[:300]}")
    if previous is not None:
        outcome.runs = previous.runs + 1
        outcome.fix_rounds = previous.fix_rounds + 1
        if outcome.status == "error":  # the last trustworthy verdict stands
            outcome.blocking = previous.blocking
            outcome.snapshot = outcome.snapshot or previous.snapshot
    return outcome
