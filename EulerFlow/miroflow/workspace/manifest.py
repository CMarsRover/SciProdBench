# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""File manifests: workspace snapshots + created/modified/unchanged diff (§8).

There was previously *no* "which files did the sandbox create/modify" record —
cleanup just ``docker cp``'d the whole task dir. This adds:

- ``snapshot_tree(root)`` → ``{rel_path: {size, mtime, sha256?}}`` for a host
  directory (bind backend, or already-copied artifacts).
- ``diff_manifests(initial, final)`` → ``{created, modified, unchanged}``.

sha256 is best-effort and skipped for files above ``hash_max_bytes`` (marked
``hash_skipped``); those fall back to size+mtime for change detection. The
``too_large`` flag piggy-backs the §6.3 copy-size guardrail.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Dict

# Files above this skip sha256 and compare by size+mtime only.
DEFAULT_HASH_MAX_BYTES = 8 * 1024 * 1024  # 8 MiB

Manifest = Dict[str, Dict[str, Any]]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_tree(
    root: "Path | str",
    *,
    hash_max_bytes: int = DEFAULT_HASH_MAX_BYTES,
    with_hash: bool = True,
) -> Manifest:
    """Snapshot a directory tree into ``{rel_posix_path: entry}``.

    ``entry`` = ``{size, mtime, sha256?|hash_skipped}``. Missing root → ``{}``.
    Symlinks and unreadable files are skipped best-effort.
    """
    root = Path(root)
    out: Manifest = {}
    if not root.exists():
        return out
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            fp = Path(dirpath) / name
            try:
                if fp.is_symlink() or not fp.is_file():
                    continue
                st = fp.stat()
                rel = fp.relative_to(root).as_posix()
                entry: Dict[str, Any] = {
                    "size": st.st_size,
                    "mtime": round(st.st_mtime, 6),
                }
                if with_hash and st.st_size <= hash_max_bytes:
                    try:
                        entry["sha256"] = _sha256(fp)
                    except OSError:
                        entry["hash_skipped"] = True
                elif with_hash:
                    entry["hash_skipped"] = True
                out[rel] = entry
            except OSError:
                continue
    return out


def _changed(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """Did file entry change between snapshots ``a`` (initial) and ``b`` (final)?

    Prefer sha256 when both have it; otherwise fall back to size+mtime."""
    if "sha256" in a and "sha256" in b:
        return a["sha256"] != b["sha256"]
    return a.get("size") != b.get("size") or a.get("mtime") != b.get("mtime")


def diff_manifests(initial: Manifest, final: Manifest) -> Dict[str, list[str]]:
    """Classify ``final`` against ``initial`` into created/modified/unchanged.

    (Deletions aren't reported — the interesting signal is what the sandbox
    *produced*, mirroring the artifact-collection intent.)
    """
    created: list[str] = []
    modified: list[str] = []
    unchanged: list[str] = []
    for path, fentry in final.items():
        if path not in initial:
            created.append(path)
        elif _changed(initial[path], fentry):
            modified.append(path)
        else:
            unchanged.append(path)
    return {
        "created": sorted(created),
        "modified": sorted(modified),
        "unchanged": sorted(unchanged),
    }
