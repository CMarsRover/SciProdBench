"""Parse local PDFs with MinerU; write completed results outside the repository."""
import argparse
import json
import math
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import stat
import tempfile
import time
import uuid
import zipfile

import requests

BASE_URL = "https://mineru.net/api/v4"
BATCH_SIZE = 50
REQUEST_TIMEOUT = (15, 120)
COMPLETION_MARKER = ".mineru-complete.json"


def get_pdf_files(folder):
    root = Path(folder).resolve()
    return [(str(p), str(p.parent.relative_to(root)))
            for p in sorted(root.rglob("*")) if p.is_file() and p.suffix.lower() == ".pdf"]


def output_target(output_dir, pdf, rel_dir):
    root = Path(output_dir).resolve()
    target = (root / rel_dir / Path(pdf).stem).resolve()
    if target == root or root not in target.parents:
        raise ValueError("Local PDF output path escapes the output directory")
    return target


def is_complete(target):
    marker = Path(target) / COMPLETION_MARKER
    if not marker.is_file():
        return False
    try:
        return json.loads(marker.read_text(encoding="utf-8")).get("complete") is True
    except (OSError, ValueError, AttributeError):
        return False


def safe_extract(archive, destination):
    root = Path(destination).resolve()
    with zipfile.ZipFile(archive) as zf:
        for member in zf.infolist():
            name = member.filename
            parts = PurePosixPath(name).parts
            if (chr(92) in member.orig_filename or PurePosixPath(name).is_absolute()
                    or PureWindowsPath(name).drive or ".." in parts
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("Unsafe archive member rejected")
            target = (root / name).resolve()
            if target != root and root not in target.parents:
                raise ValueError("Archive member escapes extraction directory")
        zf.extractall(root)


def download_file(url, save_path):
    with requests.get(url, stream=True, timeout=REQUEST_TIMEOUT) as response:
        response.raise_for_status()
        with open(save_path, "wb") as stream:
            for chunk in response.iter_content(chunk_size=8192):
                stream.write(chunk)


def publish_result(url, target, data_id):
    """Extract in a temporary sibling and atomically publish only after success."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(f"Output exists without a completion marker: {target}")
    stage = Path(tempfile.mkdtemp(prefix=".mineru-pending-", dir=target.parent))
    try:
        archive = stage / "result.zip"
        result = stage / "result"
        result.mkdir()
        download_file(url, archive)
        safe_extract(archive, result)
        (result / COMPLETION_MARKER).write_text(
            json.dumps({"complete": True, "data_id": data_id}), encoding="utf-8")

        if target.exists():
            raise FileExistsError(f"Output appeared during processing: {target}")
        result.rename(target)
    finally:
        shutil.rmtree(stage)


def process_batch(file_items, output_dir, headers, poll_timeout=3600):
    submitted = {}
    payload = []
    targets = set()
    for pdf, rel_dir in file_items:
        data_id = uuid.uuid4().hex
        target = output_target(output_dir, pdf, rel_dir)
        if target in targets:
            raise ValueError("Multiple PDFs resolve to the same output target")
        targets.add(target)
        submitted[data_id] = (pdf, Path(pdf).name, target)
        payload.append({"name": Path(pdf).name, "data_id": data_id})

    response = requests.post(f"{BASE_URL}/file-urls/batch", headers=headers,
                             json={"files": payload, "model_version": "vlm"},
                             timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    data = response.json()
    if data.get("code") != 0:
        raise RuntimeError("MinerU rejected the batch upload request")
    batch = data["data"]
    if len(batch["file_urls"]) != len(payload):
        raise RuntimeError("MinerU returned an unexpected upload URL count")
    for item, url in zip(payload, batch["file_urls"]):
        with open(submitted[item["data_id"]][0], "rb") as stream:
            response = requests.put(url, data=stream, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()

    deadline = time.monotonic() + poll_timeout
    finished = set()
    while len(finished) < len(submitted):
        if time.monotonic() >= deadline:
            raise TimeoutError("MinerU polling exceeded --poll-timeout")
        response = requests.get(f"{BASE_URL}/extract-results/batch/{batch['batch_id']}",
                                headers=headers, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        data = response.json()
        if data.get("code") != 0:
            raise RuntimeError("MinerU rejected the result status request")
        for item in data["data"]["extract_result"]:
            data_id = item.get("data_id")
            if data_id not in submitted:
                raise ValueError("MinerU returned an unknown data_id")
            _, expected_name, target = submitted[data_id]

            if item.get("file_name") != expected_name:
                raise ValueError("MinerU returned an unexpected filename")
            if data_id in finished:
                continue
            if item["state"] == "failed":
                raise RuntimeError(f"MinerU failed to parse local PDF: {expected_name}")
            if item["state"] == "done":
                publish_result(item["full_zip_url"], target, data_id)
                finished.add(data_id)
                print(f"Parsed: {target}")
        if len(finished) < len(submitted):
            time.sleep(min(15, max(0, deadline - time.monotonic())))


def main():
    parser = argparse.ArgumentParser(description="Parse local PDFs with MinerU.")
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--output-dir", required=True, help="Directory outside this repository")
    parser.add_argument("--poll-timeout", type=float, default=3600,
                        help="Maximum polling duration per batch in seconds (default: 3600)")
    args = parser.parse_args()
    input_dir = Path(args.input_dir).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    repo_dir = Path(__file__).resolve().parents[1]
    if output_dir == repo_dir or repo_dir in output_dir.parents:
        parser.error("--output-dir must be outside this repository")
    if not input_dir.is_dir():
        parser.error("--input-dir must be an existing directory")
    if not math.isfinite(args.poll_timeout) or args.poll_timeout <= 0:
        parser.error("--poll-timeout must be positive")
    token = os.environ.get("MINERU_API_TOKEN", "").strip()
    if not token:
        parser.error("Set MINERU_API_TOKEN before submitting PDFs to MinerU")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    try:
        pending = [(pdf, rel) for pdf, rel in get_pdf_files(input_dir)
                   if not is_complete(output_target(output_dir, pdf, rel))]
        for offset in range(0, len(pending), BATCH_SIZE):
            process_batch(pending[offset:offset + BATCH_SIZE], output_dir, headers,
                          args.poll_timeout)
            if offset + BATCH_SIZE < len(pending):
                time.sleep(65)
        print(f"Completed {len(pending)} pending PDFs.")
    except (OSError, ValueError, RuntimeError, requests.RequestException, zipfile.BadZipFile) as exc:

        parser.exit(1, f"MinerU processing failed ({type(exc).__name__}); no incomplete result is marked complete.\n")


if __name__ == "__main__":
    main()
