"""Verify the pinned repository, packages, and visible task artifacts."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path


def _version_matches(observed: str, expected: str) -> bool:
    """CPU wheels sometimes drop the PEP 440 local label (0.24.0 vs 0.24.0+cpu)."""
    if observed == expected:
        return True
    return observed.split("+", 1)[0] == expected.split("+", 1)[0]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def repository_tree_sha256(root: Path) -> str:
    """Hash the pristine upstream tree, excluding task-local additions."""
    digest = hashlib.sha256()
    files = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if relative.parts[:2] == ("references", "seti_mls"):
            continue
        if relative.name.startswith(".mlsbench-"):
            continue
        files.append((relative.as_posix(), path))
    for relative, path in sorted(files):
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update(bytes.fromhex(sha256(path)))
    return digest.hexdigest()


def verify(workspace: Path) -> dict:
    manifest_path = workspace / "environment_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    repository = workspace / "torchvision"
    source_lock = json.loads((repository / ".mlsbench-source.json").read_text())
    expected_source = manifest["source_repository"]
    checks = {
        "source_commit": source_lock.get("commit") == expected_source["commit"],
        "source_tarball": (
            source_lock.get("tarball_sha256") == expected_source["tarball_sha256"]
        ),
        "requirements_lock": (
            sha256(workspace / "requirements.lock")
            == manifest["runtime"]["requirements_sha256"]
        ),
    }
    expected_tree = (repository / ".mlsbench-tree.sha256").read_text().strip()
    observed_tree = repository_tree_sha256(repository)
    checks["repository_tree_lock"] = observed_tree == expected_tree
    checks["repository_tree"] = observed_tree == expected_source["tree_sha256"]

    package_map = {
        "torch": "torch",
        "torchvision": "torchvision",
        "numpy": "numpy",
        "scipy": "scipy",
        "scikit-learn": "scikit-learn",
        "pytest": "pytest",
    }
    versions = {}
    for key, distribution in package_map.items():
        versions[key] = importlib.metadata.version(distribution)
        expected = manifest["runtime"][key]
        checks[f"package:{key}"] = _version_matches(versions[key], expected)
    for distribution, expected in manifest["locked_packages"].items():
        versions[distribution] = importlib.metadata.version(distribution)
        checks[f"package:{distribution}"] = _version_matches(versions[distribution], expected)

    data_root = repository / manifest["workspace"]["data_root"]
    artifact_hashes = {}
    for name, expected in manifest["visible_artifacts"].items():
        observed = sha256(data_root / name)
        artifact_hashes[name] = observed
        checks[f"artifact:{name}"] = observed == expected

    result = {
        "ok": all(checks.values()),
        "task_id": manifest["task_id"],
        "source_commit": source_lock.get("commit"),
        "repository_tree_sha256": observed_tree,
        "package_versions": versions,
        "artifact_sha256": artifact_hashes,
        "checks": checks,
    }
    if not result["ok"]:
        raise RuntimeError(json.dumps(result, indent=2, sort_keys=True))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, default=Path("/workspace"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify(args.workspace)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered)
    sys.stdout.write(rendered)


if __name__ == "__main__":
    main()
