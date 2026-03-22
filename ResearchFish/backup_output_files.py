from __future__ import annotations

import argparse
import shutil
from pathlib import Path

DEFAULT_SUFFIXES = [
    "_restored_sections.json",
    "_epistemic_units.json",
    "_epistemic_units_corrected.json",
]


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="备份 output 目录下指定后缀的结果文件，并保留原目录结构。"
    )
    ap.add_argument(
        "--output-root",
        type=Path,
        default=Path("output"),
        help="源 output 根目录 (default: output)",
    )
    ap.add_argument(
        "--backup-root",
        type=Path,
        default=Path("output_backup"),
        help="备份输出根目录 (default: output_backup)",
    )
    ap.add_argument(
        "--suffix",
        action="append",
        dest="suffixes",
        default=None,
        help=(
            "需要备份的文件后缀，可重复传入；"
            "默认仅备份 _restored_sections.json / "
            "_epistemic_units.json / _epistemic_units_corrected.json"
        ),
    )
    ap.add_argument(
        "--paper-keyword",
        action="append",
        default=None,
        help="只备份路径中包含该关键字的论文目录，可重复传入",
    )
    ap.add_argument(
        "--overwrite",
        action="store_true",
        help="如果备份文件已存在，则覆盖",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="仅打印将要备份的文件，不执行复制",
    )
    return ap.parse_args()


def should_keep(path: Path, suffixes: list[str], keywords: list[str] | None) -> bool:
    if not any(path.name.endswith(suffix) for suffix in suffixes):
        return False
    if not keywords:
        return True
    full_path = path.as_posix()
    return any(keyword in full_path for keyword in keywords)


def discover_files(output_root: Path, suffixes: list[str], keywords: list[str] | None) -> list[Path]:
    matches: list[Path] = []
    for path in sorted(output_root.rglob("*")):
        if not path.is_file():
            continue
        if should_keep(path, suffixes, keywords):
            matches.append(path)
    return matches


def backup_files(
    files: list[Path],
    output_root: Path,
    backup_root: Path,
    overwrite: bool,
    dry_run: bool,
) -> tuple[int, int]:
    copied = 0
    skipped = 0

    for src in files:
        relative_path = src.relative_to(output_root)
        dst = backup_root / relative_path

        if dst.exists() and not overwrite:
            skipped += 1
            print(f"[SKIP] {dst}")
            continue

        print(f"[COPY] {src} -> {dst}")
        if dry_run:
            continue

        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1

    return copied, skipped


def main() -> None:
    args = parse_args()
    output_root = args.output_root.resolve()
    backup_root = args.backup_root.resolve()
    suffixes = args.suffixes or DEFAULT_SUFFIXES
    keywords = args.paper_keyword

    if not output_root.exists():
        raise FileNotFoundError(f"output 根目录不存在: {output_root}")

    files = discover_files(output_root, suffixes, keywords)
    print(f"[INFO] output root: {output_root}")
    print(f"[INFO] backup root: {backup_root}")
    print(f"[INFO] suffixes: {suffixes}")
    if keywords:
        print(f"[INFO] paper keywords: {keywords}")
    print(f"[INFO] matched files: {len(files)}")

    if not files:
        print("[INFO] nothing to backup")
        return

    copied, skipped = backup_files(
        files=files,
        output_root=output_root,
        backup_root=backup_root,
        overwrite=args.overwrite,
        dry_run=args.dry_run,
    )

    if args.dry_run:
        print("[DRY-RUN] completed")
        return

    print(
        f"[DONE] copied={copied} skipped={skipped} backup_root={backup_root}"
    )


if __name__ == "__main__":
    main()
