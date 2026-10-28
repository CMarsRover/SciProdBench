"""error_logger.py – 题目错误日志管理器"""


from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .schemas import GeneratedQuestion, RubricResult


_DIM_SLUG: dict[str, str] = {
    "structure_alignment":       "struct",
    "evidence_alignment":        "evid",
    "mechanism_alignment":       "mech",
    "boundary_alignment":        "bound",
    "counterfactual_robustness": "counterfact",
    "citation_alignment":        "cite",
}

_QSPEC_SLUG: dict[str, str] = {
    "mechanism": "qspec_mech",
    "experiment": "qspec_exp",
    "confounder": "qspec_conf",
    "insufficient_context": "qspec_ctx",
}

_SAFE_RE = re.compile(r"[/\\:*?\"<>|\s]")


def _safe(name: str) -> str:
    """替换文件系统不合法字符。"""
    return _SAFE_RE.sub("_", name)


def _failed_slugs(rubric_result: RubricResult) -> list[str]:
    warning_dims = set(getattr(rubric_result, "warning_dimensions", []))
    slugs = [
        _DIM_SLUG.get(dim.value, dim.value[:8])
        for dim, score in rubric_result.scores.items()
        if not score.passed and dim.value not in warning_dims
    ]
    qspec = getattr(rubric_result, "question_specific", None)
    if qspec:
        if getattr(qspec, "status", "") == "evaluated":
            for item in qspec.failed_items():
                axis = item.get("axis", "unknown")
                slugs.append(_QSPEC_SLUG.get(axis, f"qspec_{axis}"[:16]))
        elif getattr(qspec, "status", "") == "insufficient_context":
            slugs.append(_QSPEC_SLUG["insufficient_context"])
    return list(dict.fromkeys(slugs))


def _log_filename(question_id: str, rubric_result: RubricResult) -> str:
    slug = "_".join(_failed_slugs(rubric_result)) or "unknown"
    return f"{_safe(question_id)}_{slug}.md"


class ErrorLogManager:
    """管理每道失败题目的 Markdown 错误日志。

    Args:
        base_dir: errorlogs 根目录（默认 "errorlogs"，相对于运行目录）
    """

    def __init__(self, base_dir: str | Path = "errorlogs"):
        self.base_dir = Path(base_dir)


    def paper_dir(self, paper_id: str) -> Path:
        return self.base_dir / _safe(paper_id)

    def log_path(
        self,
        paper_id: str,
        question_id: str,
        initial_rubric: RubricResult,
    ) -> Path:
        """根据**初次**失败 rubric 确定日志文件路径（文件名不随后续改写变化）。"""
        return self.paper_dir(paper_id) / _log_filename(question_id, initial_rubric)


    def write_failure(
        self,
        question: GeneratedQuestion,
        rubric_result: RubricResult,
        paper_id: str,
    ) -> Path:
        """为失败题目创建/覆盖错误日志文件。

        Returns:
            写入的文件路径
        """
        pdir = self.paper_dir(paper_id)
        pdir.mkdir(parents=True, exist_ok=True)

        fpath = pdir / _log_filename(question.question_id, rubric_result)
        ts = _now()

        lines: list[str] = [
            f"# Error Log: {question.question_id}",
            f"**Paper**: {paper_id}",
            f"**Time**: {ts}",
            f"**Overall Score**: {rubric_result.overall_score:.3f} ❌",
            "",
            "## Question",
            f"> {question.text}",
            "",
            "## Failed Dimensions",
        ]

        warning_dims = set(getattr(rubric_result, "warning_dimensions", []))
        for dim, score in rubric_result.scores.items():
            is_warning = dim.value in warning_dims
            if not getattr(score, "applicable", True):
                icon = "N/A"
            elif is_warning and not score.passed:
                icon = "⚠️"
            else:
                icon = "✅" if score.passed else "❌"
            lines += [
                "",
                f"### {dim.value}  score={score.score:.3f}  {icon}",
            ]
            if score.details:
                lines.append(score.details)
            for sub in score.sub_items:
                if not sub.get("passed"):
                    item = sub.get("item", "")
                    detail = sub.get("detail", "")
                    lines.append(f"- {item}: {detail}")

        qspec = getattr(rubric_result, "question_specific", None)
        if qspec and getattr(qspec, "status", "") != "not_generated":
            lines += [
                "",
                "## Question-Specific Rubrics",
                f"status={qspec.status} score={qspec.score:.3f} "
                f"{'✅' if qspec.passed else '❌'}",
            ]
            if qspec.missing_context:
                lines.append("### insufficient_context")
                for missing in qspec.missing_context:
                    lines.append(f"- {missing}")
            for item in qspec.items:
                icon = "✅" if item.get("passed") else "❌"
                lines.append(
                    f"### {item.get('axis', 'unknown')} / "
                    f"{item.get('item_id', '')} {icon}"
                )
                lines.append(str(item.get("criterion", "")))
                missing = item.get("missing_elements") or []
                if missing:
                    lines.append("- missing: " + ", ".join(missing))
                anchors = (item.get("required_terms") or []) + (
                    item.get("required_observables") or []
                )
                if anchors:
                    lines.append("- grounded anchors: " + ", ".join(anchors))

        fpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return fpath


    def append_rewrite(
        self,
        paper_id: str,
        question_id: str,
        initial_rubric: RubricResult,
        rw_round: int,
        new_question_text: str,
        new_rubric: RubricResult,
    ) -> None:
        """向已有日志追加一轮改写记录（每次调用 append，不覆盖）。"""
        fpath = self.log_path(paper_id, question_id, initial_rubric)
        if not fpath.exists():
            return

        ts = _now()
        icon = "✅" if new_rubric.passed else "❌"
        block_lines: list[str] = [
            "",
            "---",
            f"<!-- REWRITE ROUND {rw_round + 1} | {ts} | "
            f"overall={new_rubric.overall_score:.3f} {icon} -->",
            "",
            "**Rewritten Question**",
            f"> {new_question_text}",
            "",
            "**Score Delta**",
        ]

        for dim, new_score in new_rubric.scores.items():
            old_score = initial_rubric.scores.get(dim)
            if old_score is not None:
                delta = new_score.score - old_score.score
                sign = "+" if delta >= 0 else ""
                old_icon = "✅" if old_score.passed else "❌"
                new_icon = "✅" if new_score.passed else "❌"
                block_lines.append(
                    f"- {dim.value}: {old_score.score:.3f}{old_icon} → "
                    f"{new_score.score:.3f}{new_icon}  ({sign}{delta:.3f})"
                )

        old_qspec = getattr(initial_rubric, "question_specific", None)
        new_qspec = getattr(new_rubric, "question_specific", None)
        if old_qspec and new_qspec:
            block_lines += [
                "",
                "**Question-Specific Delta**",
                f"- status: {old_qspec.status} → {new_qspec.status}",
                f"- score: {old_qspec.score:.3f} → {new_qspec.score:.3f}",
            ]
            old_tags = old_qspec.failure_tags()
            new_tags = new_qspec.failure_tags()
            if old_tags or new_tags:
                block_lines.append(
                    f"- failures: {old_tags or 'none'} → {new_tags or 'none'}"
                )

        with fpath.open("a", encoding="utf-8") as f:
            f.write("\n".join(block_lines) + "\n")


    def mark_resolved(
        self,
        paper_id: str,
        question_id: str,
        initial_rubric: RubricResult,
        final_score: float,
        final_text: str,
    ) -> None:
        """在日志末尾追加 RESOLVED 块（保留文件，不删除）。"""
        fpath = self.log_path(paper_id, question_id, initial_rubric)
        if not fpath.exists():
            return

        ts = _now()
        block = (
            "\n---\n"
            f"<!-- RESOLVED: {ts} | final_score={final_score:.3f} ✅ -->\n\n"
            "**Final Passing Question**\n"
            f"> {final_text}\n"
        )
        with fpath.open("a", encoding="utf-8") as f:
            f.write(block)


    def find_similar_logs(
        self,
        paper_id: str,
        rubric_result: RubricResult,
        current_question_id: str = "",
        max_logs: int = 3,
        preview_lines: int = 60,
    ) -> list[str]:
        """查找与当前失败维度相似的历史错误日志内容。

        搜索顺序：
          1. 同 paper 目录（同一图谱，模式最相关）
          2. 跨 paper 补充（如数量不足 max_logs）

        匹配逻辑：文件名中含有任一失败维度 slug 即视为相似。
        排除当前 question_id 本身，避免自引用。

        Returns:
            list[str]: 每条为一份日志的前 preview_lines 行文本，
                       以 ``<!-- filename -->`` 开头，便于模型识别来源。
        """
        target_slugs = set(_failed_slugs(rubric_result))
        if not target_slugs:
            return []

        candidates: list[Path] = []


        pdir = self.paper_dir(paper_id)
        if pdir.exists():
            candidates += self._match_files(pdir, target_slugs, current_question_id)


        if len(candidates) < max_logs and self.base_dir.exists():
            for sibling_dir in sorted(self.base_dir.iterdir()):
                if not sibling_dir.is_dir() or sibling_dir == pdir:
                    continue
                candidates += self._match_files(sibling_dir, target_slugs, current_question_id)
                if len(candidates) >= max_logs * 2:
                    break


        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        candidates = candidates[:max_logs]

        results: list[str] = []
        for log_path in candidates:
            all_lines = log_path.read_text(encoding="utf-8").splitlines()
            preview = "\n".join(all_lines[:preview_lines])
            if len(all_lines) > preview_lines:
                preview += f"\n... ({len(all_lines) - preview_lines} more lines)"
            results.append(f"<!-- {log_path.name} -->\n{preview}")

        return results

    @staticmethod
    def _match_files(
        directory: Path,
        target_slugs: set[str],
        exclude_qid: str,
    ) -> list[Path]:
        """在 directory 下查找文件名包含任一 target_slug 的 .md 文件。"""
        matched: list[Path] = []
        for f in directory.glob("*.md"):
            if exclude_qid and f.name.startswith(_safe(exclude_qid)):
                continue
            stem_parts = set(f.stem.split("_"))
            if stem_parts & target_slugs:
                matched.append(f)
        return matched


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
