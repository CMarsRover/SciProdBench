#!/usr/bin/env python3
"""重建 benchmarks/sciprodbench/tasks/<subject>/<RR|RRE>/<qid>/ 修订版题集。

来源：
  RR  -> original/tasks/<subject>/<qid>/{text.json,rubrics.json}（冻结快照，不改动）
  RRE -> <harbor_root>/<subject>/<qid>/ 的 Harbor 任务包（不含 rollout、judge_cache 等运行产物）
随后按 reviews/2026-11-17/patches/*.json 逐条应用已决定的修订（old 值必须精确匹配），
并写出 tasks/manifest.json 与 reviews/2026-11-17/applied_edits.json。

用法（仓库根目录）：
  python3 benchmarks/sciprodbench/reviews/2026-11-17/build_tasks.py --harbor-root /path/to/harborformat
不给 --harbor-root 时保留现有 RRE 目录内容不重拷，只能在 tasks/ 已存在时使用 --patch-only。
"""
from __future__ import annotations
import argparse, hashlib, json, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1]
ORIG = BENCH / "original"
TASKS = BENCH / "tasks"
PATCHES = HERE / "patches"
IGNORE = shutil.ignore_patterns("rollout", ".claude", "__pycache__", ".DS_Store", "judge_cache",
                                ".pytest_cache", "*.pyc")

# 用户确认的模式改判：冻结清单 original/manifest.json 不改动，改判只记录在这里。
MODE_OVERRIDES = {
    # 清单标记 RRE，但标准 Harbor 目录中从来没有对应任务包，按用户 2026-11-18 的决定归 RR。
    ("chemistry", "q_67739ef4"): "RR",
}


def apply_mode_overrides(manifest: dict) -> list[dict]:
    changed = []
    for t in manifest["tasks"]:
        new = MODE_OVERRIDES.get((t["subject"], t["qid"]))
        if new and new != t["mode"]:
            changed.append({"subject": t["subject"], "qid": t["qid"],
                            "manifest_mode": t["mode"], "mode": new})
            t["original_mode"] = t["mode"]
            t["mode"] = new
    return changed


def rubric_file(task_dir: Path, mode: str) -> Path:
    p = task_dir / "tests" / "rubrics" / "report_rubrics.json"
    return p if mode == "RRE" and p.exists() else task_dir / "rubrics.json"


def load_rubrics(path: Path):
    data = json.loads(path.read_text("utf-8"))
    return data, (data["rubrics"] if isinstance(data, dict) else data)


def dump(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf-8")


def build(harbor_root: Path | None, manifest: dict) -> None:
    if TASKS.exists():
        shutil.rmtree(TASKS)
    for t in manifest["tasks"]:
        s, q, mode = t["subject"], t["qid"], t["mode"]
        dst = TASKS / s / mode / q
        src_orig = ORIG / "tasks" / s / q
        hsrc = harbor_root / s / q if harbor_root else None
        if mode == "RRE" and hsrc and hsrc.is_dir():
            shutil.copytree(hsrc, dst, ignore=IGNORE)
        else:
            shutil.copytree(src_orig, dst, ignore=IGNORE)
            if mode == "RRE":
                (dst / "MISSING_HARBOR_PACKAGE.md").write_text(
                    "正式清单标记本题为 RRE，但标准 Harbor 目录中没有对应任务包；"
                    "此处仅保留原始题干与 Rubric，暂不可执行。\n", "utf-8")


def apply_patches(manifest: dict) -> list[dict]:
    mode_of = {(t["subject"], t["qid"]): t["mode"] for t in manifest["tasks"]}
    applied, errors = [], []
    for pf in sorted(PATCHES.glob("*.json")):
        for item in json.loads(pf.read_text("utf-8")):
            if item.get("decision") != "apply":
                continue
            s, q = item["subject"], item["qid"]
            tdir = TASKS / s / mode_of[(s, q)] / q
            for e in item.get("edits", []):
                tag = f"{pf.name}:{item['issue_id']}:{e.get('rubric_id') or e.get('file')}"
                try:
                    if e["target"] == "rubric":
                        rp = rubric_file(tdir, mode_of[(s, q)])
                        data, rubrics = load_rubrics(rp)
                        hit = [r for r in rubrics if r["id"] == e["rubric_id"]]
                        if len(hit) != 1:
                            raise ValueError("rubric id not unique/found")
                        if hit[0].get(e["field"]) != e["old"]:
                            raise ValueError("old value mismatch")
                        hit[0][e["field"]] = e["new"]
                        dump(rp, data)
                        rel = rp.relative_to(BENCH)
                    else:  # target == "text": 题干子串替换
                        fp = tdir / e["file"]
                        if fp.suffix == ".json":
                            data = json.loads(fp.read_text("utf-8"))
                            if data[e["field"]].count(e["old"]) != 1:
                                raise ValueError("old substring count != 1")
                            data[e["field"]] = data[e["field"]].replace(e["old"], e["new"])
                            dump(fp, data)
                        else:
                            txt = fp.read_text("utf-8")
                            if txt.count(e["old"]) != 1:
                                raise ValueError("old substring count != 1")
                            fp.write_text(txt.replace(e["old"], e["new"]), "utf-8")
                        rel = fp.relative_to(BENCH)
                    applied.append({"issue_id": item["issue_id"], "subject": s, "qid": q,
                                    "mode": mode_of[(s, q)], "file": str(rel), **e})
                except Exception as ex:  # noqa: BLE001
                    errors.append(f"{tag}: {ex}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(f"{len(errors)} patch edits failed")
    return applied


def write_manifest(manifest: dict, applied: list[dict]) -> None:
    touched = {}
    for a in applied:
        touched.setdefault((a["subject"], a["qid"]), set()).add(a["issue_id"])
    out = {"built_from": "original/manifest.json + harbor RRE packages + reviews/2026-11-17/patches",
           "layout": "tasks/<subject>/<RR|RRE>/<qid>/", "tasks": []}
    for t in manifest["tasks"]:
        s, q, mode = t["subject"], t["qid"], t["mode"]
        tdir = TASKS / s / mode / q
        rp = rubric_file(tdir, mode)
        _, rubrics = load_rubrics(rp)
        files = {str(p.relative_to(tdir)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted(tdir.rglob("*")) if p.is_file()}
        entry = {
            "subject": s, "qid": q, "mode": mode,
            "path": str(tdir.relative_to(BENCH)),
            "harbor_package": (tdir / "task.toml").exists(),
            "rubric_file": str(rp.relative_to(tdir)),
            "rubric_count": len(rubrics), "original_rubric_count": t["rubric_count"],
            "applied_issue_ids": sorted(touched.get((s, q), [])),
            "sha256": files,
        }
        if "original_mode" in t:
            entry["manifest_mode"] = t["original_mode"]
        out["tasks"].append(entry)
    out["question_count"] = len(out["tasks"])
    out["rubric_count"] = sum(t["rubric_count"] for t in out["tasks"])
    dump(TASKS / "manifest.json", out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--harbor-root", type=Path)
    args = ap.parse_args()
    manifest = json.loads((ORIG / "manifest.json").read_text("utf-8"))
    if not args.harbor_root:
        raise SystemExit("--harbor-root is required")
    for c in apply_mode_overrides(manifest):
        print(f"mode override: {c['subject']}/{c['qid']} {c['manifest_mode']} -> {c['mode']}")
    build(args.harbor_root, manifest)
    applied = apply_patches(manifest)
    dump(HERE / "applied_edits.json", applied)
    write_manifest(manifest, applied)
    print(f"built {len(manifest['tasks'])} tasks; applied {len(applied)} edits")


if __name__ == "__main__":
    main()
