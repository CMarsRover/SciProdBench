"""grade_papers.py — EU 图驱动的论文质量分级（无 LLM 调用）

基于 2026-05-12 9 篇 pilot 数据归纳出的经验规则：

    passed > 0  ⟺  (formulation >= 1)  OR  (boundary >= 2)

在 9 篇 pilot 上 9/9 准确。本脚本扫描 output_clean/ 下所有论文的
{paper_id}_hierarchy.json，按规则分 S/A/B/C 四级，写到 paper_tiers.json。

Usage:
    python grade_papers.py                       # 扫所有论文
    python grade_papers.py -o custom_path.json   # 自定义输出
    python grade_papers.py -v                    # 详细输出（含每篇分数）

Output (paper_tiers.json):
    {
      "tier_distribution": {"S": 22, "A": 31, "B": 50, "C": 54},
      "rankings": [{"paper_id": ..., "tier": "S", "score": 13.0, ...}, ...],
      "tier_rule": {...},
      ...
    }
"""

from __future__ import annotations

import argparse
import json
import logging
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Final

logger = logging.getLogger("grade_papers")

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
OUTPUT_CLEAN: Final[Path] = REPO_ROOT / "output_clean"
BATCH_REVIEW: Final[Path] = REPO_ROOT / "ResearchFish" / "batch_review"
DEFAULT_OUTPUT: Final[Path] = BATCH_REVIEW / "paper_tiers.json"

# Productivity score weights (calibrated from 9-paper pilot)
# 排名高 → 预期 passed 多
W_FORMULATION: Final[float] = 1.5
W_BOUNDARY: Final[float] = 1.0
W_ASSUMPTION: Final[float] = 0.5
W_MECHANISM: Final[float] = 0.3
W_CLAIM: Final[float] = 0.2


@dataclass(frozen=True)
class PaperGrade:
    paper_id: str
    tier: str
    score: float
    total_nodes: int
    total_edges: int
    edge_density: float
    formulation: int
    boundary: int
    mechanism: int
    assumption: int
    claim: int
    evidence: int
    experiment: int
    contrast: int
    open_count: int

    @property
    def passed_predicted(self) -> int:
        """根据 score 粗略预估 passed 题数（仅供参考）。"""
        if self.tier == "S":
            return 3
        if self.tier == "A":
            return 1
        return 0


def _classify(formulation: int, boundary: int, mechanism: int, total_nodes: int) -> str:
    """4 级分类规则。S 最高，C 最低。"""
    if (formulation >= 3) or (boundary >= 3) or (formulation >= 1 and boundary >= 2):
        return "S"
    if (formulation >= 1) or (boundary >= 2):
        return "A"
    if (mechanism >= 2) and (total_nodes >= 13):
        return "B"
    return "C"


def grade_one(paper_id: str, hierarchy_path: Path) -> PaperGrade | None:
    """读单篇 hierarchy.json 并产出分级。读失败返回 None。"""
    try:
        h = json.loads(hierarchy_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("[%s] failed to read hierarchy: %s", paper_id, exc)
        return None

    stats = h.get("statistics", {})
    dim_counts = stats.get("units_by_dimension", {})

    f = int(dim_counts.get("formulation", 0))
    b = int(dim_counts.get("boundary", 0))
    m = int(dim_counts.get("mechanism", 0))
    a = int(dim_counts.get("assumption", 0))
    c = int(dim_counts.get("claim", 0))
    e = int(dim_counts.get("evidence", 0))
    ex = int(dim_counts.get("experiment", 0))
    ct = int(dim_counts.get("contrast", 0))
    op = int(dim_counts.get("open", 0))

    total_nodes = int(stats.get("total_units", 0))
    total_edges = int(stats.get("total_edges", 0))
    edge_density = round(total_edges / total_nodes, 3) if total_nodes else 0.0

    score = round(
        f * W_FORMULATION
        + b * W_BOUNDARY
        + a * W_ASSUMPTION
        + m * W_MECHANISM
        + c * W_CLAIM,
        2,
    )

    tier = _classify(f, b, m, total_nodes)

    return PaperGrade(
        paper_id=paper_id,
        tier=tier,
        score=score,
        total_nodes=total_nodes,
        total_edges=total_edges,
        edge_density=edge_density,
        formulation=f,
        boundary=b,
        mechanism=m,
        assumption=a,
        claim=c,
        evidence=e,
        experiment=ex,
        contrast=ct,
        open_count=op,
    )


def scan_all_papers() -> tuple[list[PaperGrade], list[str]]:
    """遍历 output_clean/ 下所有目录，返回 (grades, skipped_ids)。"""
    if not OUTPUT_CLEAN.exists():
        raise FileNotFoundError(f"output_clean 目录不存在: {OUTPUT_CLEAN}")

    grades: list[PaperGrade] = []
    skipped: list[str] = []

    for p in sorted(OUTPUT_CLEAN.iterdir()):
        if not p.is_dir():
            continue
        hierarchy_path = p / f"{p.name}_hierarchy.json"
        if not hierarchy_path.exists():
            skipped.append(p.name)
            continue
        g = grade_one(p.name, hierarchy_path)
        if g is None:
            skipped.append(p.name)
        else:
            grades.append(g)

    grades.sort(key=lambda g: (g.score, g.total_nodes), reverse=True)
    return grades, skipped


def build_report(grades: list[PaperGrade], skipped: list[str]) -> dict:
    tier_counts = Counter(g.tier for g in grades)
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_papers": len(grades),
        "skipped_count": len(skipped),
        "skipped_papers": skipped,
        "tier_rule": {
            "S": "(formulation >= 3) OR (boundary >= 3) OR (formulation >= 1 AND boundary >= 2)",
            "A": "(formulation >= 1) OR (boundary >= 2)",
            "B": "(mechanism >= 2) AND (total_nodes >= 13)",
            "C": "remainder",
        },
        "score_formula": (
            f"formulation*{W_FORMULATION} + boundary*{W_BOUNDARY} "
            f"+ assumption*{W_ASSUMPTION} + mechanism*{W_MECHANISM} "
            f"+ claim*{W_CLAIM}"
        ),
        "pilot_validation": {
            "note": "rule derived from 9-paper pilot 2026-05-12; predicted 9/9",
            "tier_to_expected_passed": {"S": "~3", "A": "~1", "B": "~0-1", "C": "~0"},
        },
        "tier_distribution": dict(tier_counts),
        "rankings": [asdict(g) for g in grades],
    }


def _print_tier_summary(grades: list[PaperGrade]) -> None:
    by_tier: dict[str, list[PaperGrade]] = {"S": [], "A": [], "B": [], "C": []}
    for g in grades:
        by_tier[g.tier].append(g)

    for tier in ("S", "A", "B", "C"):
        items = by_tier[tier]
        logger.info("")
        logger.info("─" * 72)
        logger.info("Tier %s: %d papers", tier, len(items))
        logger.info("─" * 72)
        sample = items[:5] if tier in ("S", "A") else items[:3]
        for g in sample:
            logger.info(
                "  [%s] %5.2f  f=%d b=%d m=%d a=%d  n=%d  %s",
                g.tier, g.score, g.formulation, g.boundary, g.mechanism,
                g.assumption, g.total_nodes, g.paper_id[:54],
            )
        if len(items) > len(sample):
            logger.info("  ... 其余 %d 篇见 paper_tiers.json", len(items) - len(sample))


def main() -> None:
    ap = argparse.ArgumentParser(
        description="按 EU 图维度分布给论文分级（S/A/B/C）"
    )
    ap.add_argument(
        "--output", "-o",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"输出 JSON 路径 (默认 {DEFAULT_OUTPUT})",
    )
    ap.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="详细日志：打印每篇分数",
    )
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)-7s %(message)s",
    )

    logger.info("scanning %s ...", OUTPUT_CLEAN)
    grades, skipped = scan_all_papers()

    if not grades:
        logger.error("no papers graded; nothing written")
        return

    report = build_report(grades, skipped)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    logger.info("=" * 72)
    logger.info("graded: %d  |  skipped: %d", len(grades), len(skipped))
    tier_counts = Counter(g.tier for g in grades)
    for tier in ("S", "A", "B", "C"):
        cnt = tier_counts.get(tier, 0)
        share = cnt / len(grades) * 100 if grades else 0.0
        logger.info("  %s: %3d papers  (%5.1f%%)", tier, cnt, share)

    _print_tier_summary(grades)

    logger.info("")
    logger.info("output written: %s", args.output)


if __name__ == "__main__":
    main()
