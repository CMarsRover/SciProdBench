"""Prepare one paper and runtime-only model settings outside the source repository."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
from urllib.parse import urlsplit


MODULE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = MODULE_ROOT.parent


def prepare_run(run_dir: Path, model: str, base_url: str | None = None) -> Path:
    """Create a new run directory, never overwriting an existing run."""
    run_dir = run_dir.expanduser().resolve()
    if run_dir == REPO_ROOT or REPO_ROOT in run_dir.parents:
        raise ValueError("--run-dir must be outside the source repository")
    if run_dir.exists():
        raise FileExistsError("Run directory already exists; choose a new --run-dir")
    api_key = os.environ.get("GRAPH_API_KEY", "").strip()
    if not api_key:
        raise ValueError("Set GRAPH_API_KEY in the environment before preparing a run")
    if not model.strip():
        raise ValueError("--model must name an available OpenAI-compatible model")
    endpoint = base_url or os.environ.get("GRAPH_API_BASE_URL") or "https://api.openai.com/v1"
    parsed = urlsplit(endpoint)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("API base URL must be an HTTP(S) URL without embedded credentials")
    example = MODULE_ROOT / "examples" / "paper"
    for name in ("paper.pdf", "paper_content_list.json"):
        if not (example / name).is_file():
            raise FileNotFoundError(f"Missing single-paper input: {name}")
    run_dir.mkdir(parents=True, mode=0o700, exist_ok=False)
    config_dir = run_dir / "config"
    config_dir.mkdir(mode=0o700)
    config_path = config_dir / "model.yaml"
    config = {"provider": "openai", "model_name": model, "api_base_url": endpoint, "api_key": api_key}
    descriptor = os.open(config_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:

        json.dump(config, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    inputs = run_dir / "inputs" / "paper" / "vlm"
    inputs.mkdir(parents=True)
    for name in ("paper.pdf", "paper_content_list.json"):
        shutil.copyfile(example / name, inputs / name)
    return config_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path, help="New output directory outside this repository")
    parser.add_argument("--model", required=True, help="Available OpenAI-compatible model name")
    parser.add_argument("--base-url", default=None, help="Override GRAPH_API_BASE_URL")
    args = parser.parse_args()
    try:
        config_path = prepare_run(args.run_dir, args.model, args.base_url)
    except (ValueError, OSError) as error:
        parser.exit(2, f"Preparation failed: {error}\n")
    print(f"Runtime configuration created at {config_path}")
    print(f"Single-paper inputs copied to {config_path.parent.parent / 'inputs' / 'paper' / 'vlm'}")
    print("No model, parser or retrieval API was called.")


if __name__ == "__main__":
    main()
