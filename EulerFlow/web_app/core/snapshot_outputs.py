"""Runs inside the container. Transfer only bounded regular output files."""

import os
import stat
import sys
import zipfile
from pathlib import Path


def collect(root, stream, limit=64 * 1024 * 1024):
    with zipfile.ZipFile(stream, "w") as archive:
        for folder, dirs, files in os.walk(root):
            if Path(folder) == root:
                dirs[:] = [d for d in dirs if d in ("results", "coding")]
                files = [f for f in files if f == "report.md"]
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__")
            for name in sorted(files):
                if name.startswith("."):
                    continue
                path = Path(folder) / name
                try:
                    info = path.lstat()
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                        continue
                    if info.st_size > limit or len(archive.filelist) >= 500:
                        archive.comment = b"limited"
                        continue
                    with open(path, "rb", opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW | os.O_NONBLOCK)) as f:
                        data = f.read(info.st_size)
                    archive.writestr(path.relative_to(root).as_posix(), data)
                    limit -= len(data)
                except OSError:
                    archive.comment = b"partial"


if __name__ == "__main__":
    collect(Path("/app"), sys.stdout.buffer)
