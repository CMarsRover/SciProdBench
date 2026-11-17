#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Recover sandbox coding artifacts from eval trace JSON (no API / no re-run).

Sources (in priority order):
1. ``run_command`` heredocs (``cat > ... << 'PYEOF'``) in assistant tool-call text
2. ``CommandResult`` stdout from subsequent tool-result messages when agent ``cat``'d
   files under ``/home/user/workspace/results/``
3. Optional: re-execute recovered ``.py`` scripts into ``results/`` (--rerun-scripts)

Usage:
    uv run python scripts/recover_sandbox_from_trace.py \\
        logs/eval_batch/.../claude47/traces/task_q_c6104977_attempt_1_retry_0.json \\
        --out logs/eval_batch/.../claude47/artifacts/q_c6104977/workspace

    # Batch: all traces under a model dir
    uv run python scripts/recover_sandbox_from_trace.py \\
        --batch logs/eval_batch/eulerbench_sandbox/biology/batch_20260627_174156/claude47
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_HEREDOC_RE = re.compile(
    r"cat > (?P<path>/home/user/\S+) << ['\"]?(?P<marker>PYEOF|MDEOF|EOF)['\"]?\n"
    r"(?P<body>.*?)\n(?P=marker)",
    re.DOTALL,
)
# gemini style: cat << 'EOF' > /home/user/foo.py
_HEREDOC_ALT_RE = re.compile(
    r"cat << ['\"]?(?P<marker>PYEOF|MDEOF|EOF)['\"]? > (?P<path>/home/user/\S+)\n"
    r"(?P<body>.*?)\n(?P=marker)",
    re.DOTALL,
)
_RESULT_EXTS = {".csv", ".json", ".txt", ".tsv", ".md"}
_USE_MCP_ARGS_RE = re.compile(
    r"<tool_name>run_command</tool_name>\s*<arguments>\s*(\{.*?\})\s*</arguments>",
    re.DOTALL,
)
_SKIP_RERUN = frozenset({"rubric_custom.py", "rubric_checker.py"})
_CAT_RESULTS_RE = re.compile(
    r"cat /home/user/workspace/results/([\w./_-]+)"
)


def _parse_quoted_repr(raw: str, start: int) -> tuple[str, int] | None:
    """Parse a Python repr single/double-quoted string starting at ``start``."""
    if start >= len(raw):
        return None
    quote = raw[start]
    if quote not in ("'", '"'):
        return None
    i = start + 1
    parts: list[str] = []
    while i < len(raw):
        ch = raw[i]
        if ch == "\\":
            if i + 1 >= len(raw):
                return None
            parts.append(raw[i : i + 2])
            i += 2
            continue
        if ch == quote:
            return "".join(parts), i + 1
        parts.append(ch)
        i += 1
    return None


def _iter_cmdresult_stdout(blob: str) -> list[str]:
    """Extract CommandResult stdout fields without regex backtracking."""
    if "CommandResult" not in blob or "stdout=" not in blob:
        return []
    out: list[str] = []
    needle = "stdout="
    pos = 0
    while True:
        idx = blob.find(needle, pos)
        if idx < 0:
            break
        parsed = _parse_quoted_repr(blob, idx + len(needle))
        if parsed:
            out.append(parsed[0])
            pos = parsed[1]
        else:
            pos = idx + len(needle)
    return out


def _iter_text_blobs(obj: Any) -> list[str]:
    out: list[str] = []

    def walk(o: Any) -> None:
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            out.append(o)

    walk(obj)
    return out


def _sanitize_extracted_python(text: str) -> str:
    """Fix common heredoc/JSON corruption in recovered sandbox scripts."""
    text = re.sub(
        r"(def \w+\([^)]*\)):n\s+",
        r"\1:\n    ",
        text,
    )
    text = text.replace("N_BACKGROUND_BACTERICAL", "N_BACKGROUND_BACTERIAL")
    # glm52 simulate_threshold_assessment: tuple keys break json.dump
    text = re.sub(
        r"'species_detected_by_depth_platform': raref_1e5\.groupby\(\['platform', 'sequencing_depth'\]\)\['species_detected'\]\.first\(\)\.to_dict\(\),",
        "'species_detected_by_depth_platform': {f'{k[0]}_depth{k[1]}': v for k, v in raref_1e5.groupby(['platform', 'sequencing_depth'])['species_detected'].first().items()},",
        text,
    )
    text = re.sub(
        r"'false_positives_by_depth_platform': raref_1e5\.groupby\(\['platform', 'sequencing_depth'\]\)\['false_positives'\]\.first\(\)\.to_dict\(\),",
        "'false_positives_by_depth_platform': {f'{k[0]}_depth{k[1]}': v for k, v in raref_1e5.groupby(['platform', 'sequencing_depth'])['false_positives'].first().items()},",
        text,
    )
    # comprehensive_analysis: variable temperature sets
    if "def summarize(results, label):" in text and "temperatures=None" not in text:
        text = text.replace(
            "def summarize(results, label):\n    s = {'label': label}\n    primary = {}\n    for T in [4, 12, 20, 28]:",
            "def summarize(results, label, temperatures=None):\n    if temperatures is None:\n        temperatures = [4, 12, 20, 28]\n    s = {'label': label}\n    primary = {}\n    for T in temperatures:",
        )
        text = text.replace(
            "summary = summarize(results, label)",
            "summary = summarize(results, label, temps)",
        )
    return text


def _extract_braced_json(text: str, open_idx: int) -> str | None:
    """Return JSON object substring starting at ``open_idx`` (must be ``{``)."""
    if open_idx >= len(text) or text[open_idx] != "{":
        return None
    depth = 0
    in_str: str | None = None
    esc = False
    for i in range(open_idx, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ("'", '"'):
            in_str = ch
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx : i + 1]
    return None


def _parse_tool_args(text: str, tool_name: str) -> dict[str, Any] | None:
    m = re.search(
        rf"<tool_name>{tool_name}</tool_name>\s*<arguments>\s*",
        text,
        re.DOTALL,
    )
    if not m:
        return None
    raw = _extract_braced_json(text, m.end())
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        try:
            return json.loads(raw.replace("\n", "\\n"))
        except json.JSONDecodeError:
            return None


def _parse_run_command_args(text: str) -> dict[str, Any] | None:
    args = _parse_tool_args(text, "run_command")
    if args:
        return args
    m2 = _USE_MCP_ARGS_RE.search(text)
    if not m2:
        return None
    raw = m2.group(1)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        try:
            return json.loads(raw.replace("\n", "\\n"))
        except json.JSONDecodeError:
            return None


def _iter_heredocs(cmd: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for pat in (_HEREDOC_RE, _HEREDOC_ALT_RE):
        for m in pat.finditer(cmd):
            found.append((m.group("path"), m.group("body")))
    return found


def _classify_remote(remote: str) -> str:
    if remote.endswith(".md") and "/results/" not in remote:
        return "readme"
    ext = Path(remote).suffix.lower()
    if ext in _RESULT_EXTS or "/results/" in remote or "/workspace/results/" in remote:
        return "result"
    return "script"


def _write_text_if_changed(dest: Path, body: str) -> bool:
    if dest.is_dir():
        import shutil

        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.read_text(encoding="utf-8") == body:
        return False
    dest.write_text(body, encoding="utf-8")
    return True


def _host_path(remote: str, workspace: Path) -> Path:
    remote = remote.strip()
    if remote.startswith("/home/user/workspace/"):
        rel = remote[len("/home/user/workspace/") :]
        dest = workspace / rel
        if rel.endswith(".py") and not rel.startswith("results/"):
            return workspace / "coding" / Path(rel).name
        return dest
    if remote.startswith("/home/user/"):
        rel = remote[len("/home/user/") :]
        name = Path(rel).name
        if name.endswith(".py"):
            return workspace / "coding" / name
        return workspace / "coding" / name
    return workspace / "coding" / Path(remote).name


def _decode_stdout(raw: str) -> str:
    try:
        return ast.literal_eval(f"'{raw}'")
    except (SyntaxError, ValueError):
        return raw.encode("utf-8").decode("unicode_escape")


def extract_from_trace(trace_path: Path) -> dict[str, Any]:
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    blobs = _iter_text_blobs(data)

    scripts: dict[str, str] = {}
    readme_md: dict[str, str] = {}
    cat_outputs: dict[str, str] = {}
    commands_seen = 0
    run_python_blocks: list[str] = []

    for blob in blobs:
        if "run_command" in blob:
            args = _parse_run_command_args(blob)
            if args and isinstance(args.get("command"), str):
                commands_seen += 1
                cmd = args["command"]
                if "cat" in cmd and "/home/user/" in cmd:
                    for remote, body in _iter_heredocs(cmd):
                        kind = _classify_remote(remote)
                        if kind == "readme":
                            readme_md[remote] = body
                        elif kind == "result":
                            cat_outputs[Path(remote).name] = body
                        else:
                            scripts[remote] = body

        rpc = _parse_tool_args(blob, "run_python_code")
        if rpc and isinstance(rpc.get("code_block"), str):
            code = rpc["code_block"]
            if code.strip():
                run_python_blocks.append(code)

        if "CommandResult" in blob and "stdout=" in blob:
            for raw_stdout in _iter_cmdresult_stdout(blob):
                stdout = _decode_stdout(raw_stdout)
                # Heuristic: multi-line CSV/JSON blocks from cat batches
                if "=== " in stdout and ".csv ===" in stdout:
                    parts = re.split(r"=== ([^=]+?) ===\n", stdout)
                    it = iter(parts)
                    for header in it:
                        if not header.strip():
                            continue
                        try:
                            body = next(it)
                        except StopIteration:
                            break
                        name = Path(header.strip()).name
                        if name.endswith((".csv", ".json", ".md", ".txt")):
                            cat_outputs[name] = body.strip()
                elif stdout.count("\n") >= 2 and (
                    "," in stdout.split("\n", 1)[0] or stdout.lstrip().startswith("{")
                ):
                    # bare csv/json dump without headers — skip ambiguous singles
                    pass

        # Explicit cat results/xxx in command + following CommandResult handled above;
        # also capture single-file cat output patterns in assistant+result pairs via blobs.

    # Second pass: find cat /results/foo.csv in command blobs paired with stdout
    for i, blob in enumerate(blobs):
        if "run_command" not in blob or "cat /home/user/workspace/results/" not in blob:
            continue
        args = _parse_run_command_args(blob)
        if not args:
            continue
        cmd = str(args.get("command", ""))
        targets = _CAT_RESULTS_RE.findall(cmd)
        if not targets:
            continue
        for j in range(i + 1, min(i + 4, len(blobs))):
            next_blob = blobs[j]
            if "CommandResult" not in next_blob or "stdout=" not in next_blob:
                continue
            stdouts = _iter_cmdresult_stdout(next_blob)
            if not stdouts:
                continue
            stdout = _decode_stdout(stdouts[0])
            if len(targets) == 1 and stdout.strip():
                cat_outputs[Path(targets[0]).name] = stdout.strip()
            break

    return {
        "trace": str(trace_path),
        "commands_seen": commands_seen,
        "scripts": scripts,
        "readme_md": readme_md,
        "cat_outputs": cat_outputs,
        "run_python_blocks": run_python_blocks,
    }


def write_recovery(
    extracted: dict[str, Any],
    workspace: Path,
    *,
    rerun_scripts: bool = False,
) -> dict[str, Any]:
    workspace.mkdir(parents=True, exist_ok=True)
    coding = workspace / "coding"
    results = workspace / "results"
    coding.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)

    written: list[str] = []

    for remote, body in extracted["scripts"].items():
        if remote.endswith(".py"):
            body = _sanitize_extracted_python(body)
        dest = _host_path(remote, workspace)
        if _write_text_if_changed(dest, body):
            written.append(str(dest.relative_to(workspace.parent.parent)))

    for remote, body in extracted["readme_md"].items():
        dest = _host_path(remote, workspace)
        if _write_text_if_changed(dest, body):
            written.append(str(dest.relative_to(workspace.parent.parent)))

    for name, body in extracted["cat_outputs"].items():
        dest = results / name
        if _write_text_if_changed(dest, body):
            written.append(str(dest.relative_to(workspace.parent.parent)))

    rpc_dir = coding / "run_python_code"
    rpc_dir.mkdir(parents=True, exist_ok=True)
    for i, code in enumerate(extracted.get("run_python_blocks", []), 1):
        dest = rpc_dir / f"block_{i:03d}.py"
        body = _sanitize_extracted_python(code)
        if _write_text_if_changed(dest, body):
            written.append(str(dest.relative_to(workspace.parent.parent)))

    rerun_ok: list[str] = []
    rerun_fail: list[str] = []
    if rerun_scripts:
        _patch_workspace_scripts_inplace(workspace)
        to_run: dict[str, Path] = {}
        for remote in sorted(extracted["scripts"]):
            if remote.endswith(".py"):
                to_run[Path(remote).name] = _host_path(remote, workspace)
        for folder in (workspace, coding, rpc_dir):
            if folder.is_dir():
                for script in sorted(folder.glob("*.py")):
                    if not script.is_file():
                        continue
                    if script.name in _SKIP_RERUN:
                        continue
                    to_run.setdefault(script.name, script)
        for script in to_run.values():
            if not script.is_file():
                rerun_fail.append(f"{script.name}: missing on disk")
                continue
            ok, detail = _rerun_script(script, workspace)
            if ok:
                rerun_ok.append(script.name)
            else:
                rerun_fail.append(f"{script.name}: {detail}")

    manifest = {
        "source_trace": extracted["trace"],
        "recovery": "trace_extract",
        "commands_seen": extracted["commands_seen"],
        "written": written,
        "rerun_ok": rerun_ok,
        "rerun_fail": rerun_fail,
    }
    (workspace / "source_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def _patch_sandbox_paths(text: str, workspace: Path) -> str:
    ws = str(workspace.resolve())
    ws_results = f"{ws}/results"
    for old, new in (
        ("/home/user/workspace/results", ws_results),
        ("/home/user/workspace", ws),
        ("'/home/user/workspace/results'", f"'{ws_results}'"),
        ('"/home/user/workspace/results"', f'"{ws_results}"'),
        ("'/home/user/workspace'", f"'{ws}'"),
        ('"/home/user/workspace"', f'"{ws}"'),
        ("/home/user", ws),
        ("'/home/user'", f"'{ws}'"),
        ('"/home/user"', f'"{ws}"'),
    ):
        text = text.replace(old, new)
    return text


def _patch_workspace_scripts_inplace(workspace: Path) -> int:
    """Patch sandbox paths in all workspace ``.py`` files (enables local imports)."""
    n = 0
    for folder in (workspace, workspace / "coding", workspace / "coding" / "run_python_code"):
        if not folder.is_dir():
            continue
        for script in folder.glob("*.py"):
            if not script.is_file():
                continue
            src = script.read_text(encoding="utf-8")
            patched = _patch_sandbox_paths(src, workspace)
            if patched != src:
                script.write_text(patched, encoding="utf-8")
                n += 1
    return n


def _mirror_patched_scripts(workspace: Path) -> Path:
    """Copy all workspace .py into ``.recovery_run`` with sandbox paths patched."""
    run_dir = workspace / ".recovery_run"
    run_dir.mkdir(parents=True, exist_ok=True)
    for folder in (workspace, workspace / "coding", workspace / "coding" / "run_python_code"):
        if not folder.is_dir():
            continue
        for script in folder.glob("*.py"):
            if not script.is_file():
                continue
            patched = _patch_sandbox_paths(script.read_text(encoding="utf-8"), workspace)
            (run_dir / script.name).write_text(patched, encoding="utf-8")
    return run_dir


def _rerun_script(script: Path, workspace: Path) -> tuple[bool, str]:
    run_dir = _mirror_patched_scripts(workspace)
    runner = run_dir / script.name
    if not runner.is_file():
        return False, "missing in recovery mirror"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(run_dir.resolve())
    proc = subprocess.run(
        [sys.executable, str(runner.resolve())],
        cwd=str(workspace.resolve()),
        capture_output=True,
        text=True,
        timeout=3600,
        env=env,
    )
    if proc.returncode == 0:
        return True, proc.stdout[-500:]
    return False, (proc.stderr or proc.stdout)[-500:]


def _default_workspace_for_trace(trace_path: Path) -> Path:
    # .../claude47/traces/task_q_xxx_attempt_1_retry_0.json
    # -> .../claude47/artifacts/q_xxx/workspace
    m = re.search(r"task_(q_[a-f0-9]+)_attempt", trace_path.name)
    task_id = m.group(1) if m else trace_path.stem
    model_dir = trace_path.parent.parent
    return model_dir / "artifacts" / task_id / "workspace"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace", nargs="*", type=Path, help="trace JSON file(s)")
    ap.add_argument(
        "--batch",
        type=Path,
        help="Model dir: recover all traces/*.json into artifacts/",
    )
    ap.add_argument("--out", type=Path, help="Output workspace dir (single trace mode)")
    ap.add_argument(
        "--rerun-scripts",
        action="store_true",
        help="Execute recovered .py locally to regenerate results/ (best-effort)",
    )
    args = ap.parse_args()

    traces: list[Path] = list(args.trace)
    if args.batch:
        traces.extend(sorted(args.batch.glob("traces/task_*_attempt_*_retry_*.json")))
    if not traces:
        ap.error("Provide trace file(s) or --batch <model_dir>")

    for trace_path in traces:
        if not trace_path.is_file():
            print(f"[skip] missing {trace_path}", file=sys.stderr)
            continue
        out = args.out if args.out and len(traces) == 1 else _default_workspace_for_trace(trace_path)
        extracted = extract_from_trace(trace_path)
        manifest = write_recovery(
            extracted, out, rerun_scripts=args.rerun_scripts
        )
        print(
            f"{trace_path.name}: "
            f"scripts={len(extracted['scripts'])} "
            f"cat_outputs={len(extracted['cat_outputs'])} "
            f"rpc={len(extracted.get('run_python_blocks', []))} "
            f"written={len(manifest['written'])} "
            f"-> {out}"
        )
        if manifest["rerun_ok"]:
            print(f"  rerun ok: {manifest['rerun_ok']}")
        if manifest["rerun_fail"]:
            print(f"  rerun fail: {manifest['rerun_fail']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
