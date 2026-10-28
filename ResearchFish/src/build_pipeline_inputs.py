"""Convert structured subject inputs into sections and citation graph files."""

from __future__ import annotations

import argparse
from pathlib import Path

from subject_adapter import SubjectDataset, build_citations, build_sections


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subject-dir", type=Path, required=True,
                    help="subject_outputs/{subject} 目录（含 data/papers.json）")
    ap.add_argument("--out-root", type=Path, required=True,
                    help="产物根目录，写入 {out_root}/{paper_id}/vlm/")
    ap.add_argument("--stage", choices=("all", "sections", "citations"), default="all",
                    help="要生成哪些产物（默认 all）")
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 篇（0=不限）")

    grp = ap.add_argument_group("citations 阶段")
    grp.add_argument("--cache-dir", type=Path, default=None,
                     help="Crossref 缓存目录（默认 {out_root}/../_crossref_cache）")
    grp.add_argument("--workers", type=int, default=8,
                     help="Crossref 并发数（默认 8）")
    grp.add_argument("--max-retries", type=int, default=4,
                     help="单个 DOI 的最大重试次数（默认 4，指数退避 + 抖动）")
    grp.add_argument("--no-crossref", action="store_true",
                     help="跳过 Crossref，只用正文 bibliography 解析编号")

    args = ap.parse_args()

    dataset = SubjectDataset(args.subject_dir)
    cache_dir = args.cache_dir or (args.out_root.parent / "_crossref_cache")

    print(f"[adapter] subject_dir={args.subject_dir}")
    print(f"[adapter] out_root={args.out_root}")

    if args.stage in ("all", "sections"):
        build_sections(dataset, args.out_root, limit=args.limit)

    if args.stage in ("all", "citations"):
        build_citations(
            dataset, args.out_root, cache_dir,
            limit=args.limit,
            workers=args.workers,
            max_retries=args.max_retries,
            use_crossref=not args.no_crossref,
        )


if __name__ == "__main__":
    main()
