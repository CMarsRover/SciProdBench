"""
创建过滤后的输出目录 output_clean/，只保留 hierarchy 质量合格的论文。

筛选条件（满足其中之一即可）：
  ✅ 正常：units≥4 AND edges>0 AND 孤立率<50%
  ⚠️ 高孤立率：units≥4 AND edges>0 AND 孤立率≥50%（即 units≥4 AND edges>0）

排除条件：
  ❌ units=0（空文件）
  ❌ units<4（极少EU）
  ❌ edges=0（无边）

用法:
  python ResearchFish/batch_infer/create_filtered_output.py
  python ResearchFish/batch_infer/create_filtered_output.py --dry-run
  python ResearchFish/batch_infer/create_filtered_output.py --dest output_clean2
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_NEW = PROJECT_ROOT / "output_new"
DEFAULT_DEST = PROJECT_ROOT / "output_clean"


def _qualify(hier_path: Path) -> tuple[bool, str]:
    """返回 (是否合格, 原因说明)。"""
    if not hier_path.exists() or hier_path.stat().st_size <= 10:
        return False, "hierarchy 文件不存在或为空"

    try:
        d = json.loads(hier_path.read_text(encoding="utf-8"))
    except Exception as e:
        return False, f"JSON 解析失败: {e}"

    stats = d.get("statistics", {})
    total_units = stats.get("total_units", 0)
    total_edges = stats.get("total_edges", 0)
    validation = d.get("hierarchy", {}).get("validation", {})
    orphans = len(validation.get("orphan_units", []))
    orphan_rate = orphans / total_units if total_units > 0 else 0.0

    if total_units < 4:
        return False, f"units={total_units} < 4"
    if total_edges == 0:
        return False, f"units={total_units}, edges=0"

    tag = "正常" if orphan_rate < 0.5 else f"高孤立率({orphan_rate:.0%})"
    return True, tag


def main() -> None:
    ap = argparse.ArgumentParser(description="创建过滤后的 output_clean 目录")
    ap.add_argument("--dest", type=Path, default=DEFAULT_DEST,
                    help=f"目标目录 (default: {DEFAULT_DEST})")
    ap.add_argument("--dry-run", action="store_true",
                    help="只列出将要复制的内容，不实际操作")
    args = ap.parse_args()

    dest: Path = args.dest

    qualify_list: list[tuple[str, str]] = []
    exclude_list: list[tuple[str, str]] = []

    for paper_dir in sorted(OUTPUT_NEW.iterdir()):
        if not paper_dir.is_dir():
            continue
        stem = paper_dir.name
        hier = paper_dir / f"{stem}_hierarchy.json"
        ok, reason = _qualify(hier)
        if ok:
            qualify_list.append((stem, reason))
        else:
            exclude_list.append((stem, reason))

    print(f"合格: {len(qualify_list)} 篇  排除: {len(exclude_list)} 篇")
    print(f"目标目录: {dest}")
    print()

    if args.dry_run:
        print("--- 合格列表 (将复制) ---")
        for stem, tag in qualify_list:
            print(f"  [{tag}]  {stem}")
        print()
        print("--- 排除列表 ---")
        for stem, reason in exclude_list:
            print(f"  [{reason}]  {stem}")
        print(f"\n[DRY-RUN] 不执行实际复制")
        return

    dest.mkdir(parents=True, exist_ok=True)

    copied = 0
    for stem, tag in qualify_list:
        src_dir = OUTPUT_NEW / stem
        dst_dir = dest / stem
        dst_dir.mkdir(parents=True, exist_ok=True)

        for f in src_dir.iterdir():
            dst_f = dst_dir / f.name
            if not dst_f.exists():
                shutil.copy2(f, dst_f)
                copied += 1
            # 已存在则跳过（幂等）

        print(f"  [{tag}]  {stem}")

    print()
    print(f"完成：复制 {len(qualify_list)} 篇论文，新增文件 {copied} 个")
    print(f"目录：{dest}")


if __name__ == "__main__":
    main()
