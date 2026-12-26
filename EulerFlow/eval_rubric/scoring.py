"""AXIS75 report scores and domain-balanced RR/RRE aggregation."""
from collections import defaultdict
from statistics import mean
from typing import Any

AXES = {"EC": 0.25, "SI": 0.35, "RC": 0.25, "IF": 0.05, "CQ": 0.10}
SUBJECTS = {"biology", "chemistry", "computerscience", "physics"}


def report_score(rows: list[dict]) -> float:
    if not rows:
        raise ValueError("An absent report is not a successful judge result")
    grouped = defaultdict(list)
    identifiers = set()
    for row in rows:
        if row.get("score") not in (0, 1) or row.get("success") is not True:
            raise ValueError("Failed or non-binary judge results cannot be scored")
        axis = row.get("axis")
        if axis not in AXES or row.get("level") not in {"must", "nice"}:
            raise ValueError("Unknown rubric dimension or level")
        if row.get("polarity") not in {"positive", "negative"}:
            raise ValueError("Unknown rubric polarity")
        identifier = (axis, row.get("id", row.get("title")))
        if identifier[1] is not None:
            if identifier in identifiers:
                raise ValueError("Duplicate rubric verdict")
            identifiers.add(identifier)
        grouped[axis].append(row)
    total = 0.0
    for axis, items in grouped.items():
        if any(row["level"] == "must" and row["score"] != 1 for row in items):
            continue
        positive = {
            level: [r["score"] for r in items if r["polarity"] == "positive" and r["level"] == level]
            for level in ("must", "nice")
        }
        must, nice = positive["must"], positive["nice"]
        if must and nice:
            base = 0.75 * mean(must) + 0.25 * mean(nice)
        else:
            base = mean(must or nice) if must or nice else 1.0
        penalties = []
        for level, weight in (("must", 0.35), ("nice", 0.15)):
            failures = [1 - r["score"] for r in items if r["polarity"] == "negative" and r["level"] == level]
            penalties.append(weight * mean(failures) if failures else 0.0)
        value = max(0.0, min(1.0, base - min(0.45, sum(penalties))))
        total += AXES[axis] * value
    return total / sum(AXES[axis] for axis in grouped)


def aggregate(task_scores: list[dict]) -> dict:
    """Average declared task slots within each domain, then equally across four domains."""
    grouped: dict[str, dict[str, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    identities = set()
    for task in task_scores:
        identity = (task["model"], task["subject"], task["query_id"])
        if identity in identities:
            raise ValueError("Duplicate task slot")
        identities.add(identity)
        if task["subject"] not in SUBJECTS or task["mode"] not in {"RR", "RRE"}:
            raise ValueError("Unknown task domain or mode")
        report = task.get("report_score")
        verifier = task.get("verifier")
        if report is not None and not 0 <= report <= 1:
            raise ValueError("Report score must be in [0, 1]")
        if verifier is not None and verifier not in (0, 1):
            raise ValueError("RRE requires a binary verifier from the same trial")
        if task["mode"] == "RR":
            value = report if report is not None else 0.0
        else:
            value = (report + verifier) / 2 if report is not None and verifier is not None else 0.0
        grouped[task["model"]][task["mode"]][task["subject"]].append(value)
    output = {}
    for model, modes in grouped.items():
        result: dict[str, Any] = {"domains": {}, "denominators": {}}
        for mode in ("RR", "RRE"):
            domains = modes.get(mode, {})
            scores = {subject: mean(values) for subject, values in domains.items()}
            result["domains"][mode] = scores
            result["denominators"][mode] = {subject: len(values) for subject, values in domains.items()}
            result[mode] = mean(scores.values()) if set(scores) == SUBJECTS else None
        result["Overall"] = (result["RR"] + result["RRE"]) / 2 if result["RR"] is not None and result["RRE"] is not None else None
        output[model] = result
    return output
