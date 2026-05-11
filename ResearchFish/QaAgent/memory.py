"""
memory.py – 跨会话记忆
========================
将跨会话仍然有价值的信息持久化到磁盘。

信息类型:
  - question         : 高质量问题及其评分
  - strategy         : 子图采样策略的效果统计
  - paper_profile    : 每篇论文的维度分布特征
  - rewrite_pattern  : 改写模式（失败维度 + 改写手法 → 提升幅度）
  - rubric_failure   : Rubric 失败模式聚合（哪些维度最容易挂）
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_SAFE_RECORD_RE = re.compile(r"[/\\:*?\"<>|\s]+")


def _safe_record_fragment(value: str) -> str:
    return _SAFE_RECORD_RE.sub("_", value).strip("_")


@dataclass
class MemoryRecord:
    """一条记忆记录。"""
    record_id: str
    category: str
    paper_id: str
    data: dict[str, Any]
    score: float = 0.0
    timestamp: float = field(default_factory=time.time)
    tags: list[str] = field(default_factory=list)


class Memory:
    """基于文件系统的跨会话记忆存储。"""

    def __init__(
        self,
        memory_dir: str | Path = ".qa_memory",
        max_rewrite_records_for_summary: int = 300,
    ):
        self.dir = Path(memory_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.max_rewrite_records_for_summary = max_rewrite_records_for_summary
        self._index: dict[str, MemoryRecord] = {}
        self._load_index()

    # ── 基础 CRUD ─────────────────────────────────────────────

    def save(self, record: MemoryRecord) -> None:
        self._index[record.record_id] = record
        self._write_record(record)
        self._save_index()

    def get(self, record_id: str) -> MemoryRecord | None:
        return self._index.get(record_id)

    def query(
        self,
        category: str | None = None,
        paper_id: str | None = None,
        min_score: float = 0.0,
        tags: list[str] | None = None,
        limit: int = 50,
    ) -> list[MemoryRecord]:
        results = list(self._index.values())

        if category:
            results = [r for r in results if r.category == category]
        if paper_id:
            results = [r for r in results if r.paper_id == paper_id]
        if min_score > 0:
            results = [r for r in results if r.score >= min_score]
        if tags:
            tag_set = set(tags)
            results = [r for r in results if tag_set & set(r.tags)]

        results.sort(key=lambda r: -r.score)
        return results[:limit]

    # ── 已有写入 ──────────────────────────────────────────────

    def save_question(
        self,
        question_id: str,
        paper_id: str,
        question_text: str,
        score: float,
        rubric_details: dict[str, Any] | None = None,
    ) -> None:
        record = MemoryRecord(
            record_id=f"q_{question_id}",
            category="question",
            paper_id=paper_id,
            data={
                "question_text": question_text,
                "rubric_details": rubric_details or {},
            },
            score=score,
            tags=["generated_question"],
        )
        self.save(record)

    def save_strategy_stats(
        self,
        paper_id: str,
        strategy: str,
        avg_score: float,
        count: int,
    ) -> None:
        record = MemoryRecord(
            record_id=f"strategy_{paper_id}_{strategy}",
            category="strategy",
            paper_id=paper_id,
            data={
                "strategy": strategy,
                "avg_score": avg_score,
                "count": count,
            },
            score=avg_score,
            tags=[strategy],
        )
        self.save(record)

    def save_paper_profile(
        self,
        paper_id: str,
        dimension_counts: dict[str, int],
        edge_count: int,
        global_entropy: float,
        cited_paper_ids: list[str] | None = None,
    ) -> None:
        record = MemoryRecord(
            record_id=f"profile_{paper_id}",
            category="paper_profile",
            paper_id=paper_id,
            data={
                "dimension_counts": dimension_counts,
                "edge_count": edge_count,
                "global_entropy": global_entropy,
                "cited_paper_ids": cited_paper_ids or [],
            },
            score=0.0,
            tags=["paper_profile"],
        )
        self.save(record)

    # ── P1: 改写模式学习 ──────────────────────────────────────

    def save_rewrite_pattern(
        self,
        paper_id: str,
        question_id: str,
        rewrite_round: int,
        failed_dims: list[str],
        rewrite_type: str,
        score_before: float,
        score_after: float,
        dim_deltas: dict[str, dict[str, float]],
        text_before: str = "",
        text_after: str = "",
        question_specific_failures: list[dict[str, Any]] | None = None,
    ) -> None:
        """记录一次改写的完整模式：哪些维度失败 + 什么手法 → 各维度提升。

        dim_deltas 结构: {"mechanism_alignment": {"before": 0.45, "after": 0.78, "delta": 0.33}, ...}
        """
        delta = score_after - score_before
        failed_dims = list(dict.fromkeys(failed_dims))
        qspec_failures = self._compact_question_specific_failures(
            question_specific_failures or []
        )
        failure_signature = self._failure_signature(failed_dims, qspec_failures)
        record = MemoryRecord(
            record_id=f"rw_{question_id}_r{rewrite_round}",
            category="rewrite_pattern",
            paper_id=paper_id,
            data={
                "failed_dims": failed_dims,
                "failure_signature": failure_signature,
                "rewrite_type": rewrite_type,
                "score_before": round(score_before, 4),
                "score_after": round(score_after, 4),
                "delta": round(delta, 4),
                "dim_deltas": self._compact_dim_deltas(dim_deltas, failed_dims),
                "question_specific_failures": qspec_failures,
                "text_before": self._compact_text(text_before, 300),
                "text_after": self._compact_text(text_after, 300),
                "effective": delta > 0.01,
            },
            score=delta,
            tags=failure_signature,
        )
        self.save(record)
        self._refresh_rewrite_summary(paper_id)

    def get_effective_rewrites(
        self,
        failed_dims: list[str],
        paper_id: str | None = None,
        min_delta: float = 0.01,
        limit: int = 10,
    ) -> list[MemoryRecord]:
        """检索对特定失败维度有效的改写模式，按 delta 降序排列。

        优先返回与当前失败维度交集最大、且提升幅度最高的记录。
        """
        all_rw = self.query(
            category="rewrite_pattern",
            paper_id=paper_id,
            min_score=min_delta,
            limit=200,
        )
        if not failed_dims:
            return all_rw[:limit]

        target = set(failed_dims)

        def relevance(r: MemoryRecord) -> float:
            rec_dims = set(
                r.data.get("failure_signature")
                or r.data.get("failed_dims", [])
            )
            overlap = len(target & rec_dims)
            if not rec_dims:
                return 0.0
            return overlap / len(rec_dims) * r.score

        all_rw.sort(key=lambda r: -relevance(r))
        return [r for r in all_rw if relevance(r) > 0][:limit]

    def get_rewrite_summary(self, paper_id: str | None = None) -> dict[str, Any]:
        """返回压缩后的 rewrite 记忆摘要，供调试或后续 prompt 注入使用。"""
        if paper_id:
            record = self.get(f"rw_summary_{_safe_record_fragment(paper_id)}")
            return record.data if record else {}
        records = self.query(category="rewrite_summary", limit=100)
        return {
            r.paper_id: r.data for r in records
        }

    # ── P1: Rubric 失败模式聚合 ────────────────────────────────

    def save_rubric_failures(
        self,
        paper_id: str,
        strategy: str,
        dim_scores: dict[str, dict[str, float]],
        total_evaluated: int,
    ) -> None:
        """聚合一轮迭代中各维度的通过/失败统计。

        dim_scores 结构:
          {"mechanism_alignment": {"avg_score": 0.45, "fail_count": 3, "total": 5}, ...}
        """
        fail_counts = {
            dim: info.get("fail_count", 0)
            for dim, info in dim_scores.items()
        }
        most_failed = max(fail_counts, key=fail_counts.get) if fail_counts else ""

        record = MemoryRecord(
            record_id=f"rubfail_{paper_id}_{strategy}_{int(time.time())}",
            category="rubric_failure",
            paper_id=paper_id,
            data={
                "strategy": strategy,
                "total_evaluated": total_evaluated,
                "dim_scores": dim_scores,
                "most_failed_dim": most_failed,
            },
            score=0.0,
            tags=[strategy, most_failed] if most_failed else [strategy],
        )
        self.save(record)

    def get_failure_distribution(
        self,
        paper_id: str | None = None,
    ) -> dict[str, dict[str, Any]]:
        """汇总所有论文（或指定论文）的维度失败分布。

        返回:
          {
            "mechanism_alignment": {
                "total_fails": 12,
                "total_evals": 30,
                "fail_rate": 0.4,
                "avg_score": 0.52,
                "strategies_most_prone": ["dimension_cover", "bfs"],
            },
            ...
          }
        """
        records = self.query(category="rubric_failure", paper_id=paper_id, limit=500)
        if not records:
            return {}

        dim_fails: dict[str, int] = Counter()
        dim_totals: dict[str, int] = Counter()
        dim_score_sums: dict[str, float] = defaultdict(float)
        dim_strategy_fails: dict[str, Counter] = defaultdict(Counter)

        for r in records:
            strategy = r.data.get("strategy", "?")
            for dim, info in r.data.get("dim_scores", {}).items():
                fc = info.get("fail_count", 0)
                tc = info.get("total", 0)
                dim_fails[dim] += fc
                dim_totals[dim] += tc
                dim_score_sums[dim] += info.get("avg_score", 0.0) * tc
                if fc > 0:
                    dim_strategy_fails[dim][strategy] += fc

        result: dict[str, dict[str, Any]] = {}
        for dim in dim_totals:
            total = dim_totals[dim]
            fails = dim_fails[dim]
            result[dim] = {
                "total_fails": fails,
                "total_evals": total,
                "fail_rate": round(fails / total, 3) if total else 0.0,
                "avg_score": round(dim_score_sums[dim] / total, 4) if total else 0.0,
                "strategies_most_prone": [
                    s for s, _ in dim_strategy_fails[dim].most_common(3)
                ],
            }

        return dict(sorted(result.items(), key=lambda kv: -kv[1]["fail_rate"]))

    # ── P2: 跨论文知识迁移 ─────────────────────────────────────

    def get_cross_paper_insights(
        self,
        current_paper_id: str,
        cited_paper_ids: list[str],
    ) -> dict[str, Any]:
        """从当前论文引用的论文中提取可迁移的知识。

        仅当被引论文此前被 QaAgent 处理过（Memory 中有记录）时才有效。
        """
        insights: dict[str, Any] = {
            "found_papers": [],
            "best_strategies": [],
            "common_failures": {},
            "effective_rewrites": [],
            "transferable_count": 0,
        }

        for cpid in cited_paper_ids:
            profile = self.get(f"profile_{cpid}")
            if not profile:
                continue

            insights["found_papers"].append(cpid)
            insights["transferable_count"] += 1

            best = self.get_best_strategy(cpid)
            if best:
                insights["best_strategies"].append({
                    "paper_id": cpid,
                    "strategy": best,
                })

            failures = self.get_failure_distribution(paper_id=cpid)
            for dim, info in failures.items():
                if dim not in insights["common_failures"]:
                    insights["common_failures"][dim] = {
                        "total_fails": 0,
                        "total_evals": 0,
                        "source_papers": [],
                    }
                insights["common_failures"][dim]["total_fails"] += info["total_fails"]
                insights["common_failures"][dim]["total_evals"] += info["total_evals"]
                insights["common_failures"][dim]["source_papers"].append(cpid)

            effective_rw = self.get_effective_rewrites(
                failed_dims=[],
                paper_id=cpid,
                min_delta=0.02,
                limit=5,
            )
            for rw in effective_rw:
                insights["effective_rewrites"].append({
                    "paper_id": cpid,
                    "failed_dims": rw.data["failed_dims"],
                    "delta": rw.data["delta"],
                    "rewrite_type": rw.data["rewrite_type"],
                })

        for dim in insights["common_failures"]:
            info = insights["common_failures"][dim]
            total = info["total_evals"]
            info["fail_rate"] = round(info["total_fails"] / total, 3) if total else 0.0

        return insights

    def get_fragile_dims(
        self,
        paper_id: str | None = None,
        threshold: float = 0.3,
    ) -> list[str]:
        """返回失败率超过阈值的脆弱维度列表，按失败率降序。"""
        dist = self.get_failure_distribution(paper_id=paper_id)
        return [
            dim for dim, info in dist.items()
            if info["fail_rate"] >= threshold
        ]

    # ── 已有查询 ──────────────────────────────────────────────

    def get_best_strategy(self, paper_id: str) -> str | None:
        """返回该论文历史上平均分最高的采样策略。"""
        records = self.query(category="strategy", paper_id=paper_id)
        if not records:
            return None
        return records[0].data.get("strategy")

    # ── 持久化 ────────────────────────────────────────────────

    def _load_index(self) -> None:
        idx_path = self.dir / "_index.json"
        if idx_path.exists():
            raw = json.loads(idx_path.read_text(encoding="utf-8"))
            for rid, data in raw.items():
                self._index[rid] = MemoryRecord(**data)

    def _save_index(self) -> None:
        idx_path = self.dir / "_index.json"
        data = {rid: asdict(r) for rid, r in self._index.items()}
        idx_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _write_record(self, record: MemoryRecord) -> None:
        rpath = self.dir / f"{record.record_id}.json"
        rpath.write_text(
            json.dumps(asdict(record), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ── Memory 压缩与摘要 ─────────────────────────────────────

    @staticmethod
    def _compact_text(text: str, limit: int) -> str:
        text = " ".join((text or "").split())
        if len(text) <= limit:
            return text
        return text[: max(0, limit - 3)].rstrip() + "..."

    @staticmethod
    def _compact_dim_deltas(
        dim_deltas: dict[str, dict[str, float]],
        failed_dims: list[str],
    ) -> dict[str, dict[str, float]]:
        failed = set(failed_dims)
        selected: dict[str, dict[str, float]] = {}
        ranked = sorted(
            dim_deltas.items(),
            key=lambda kv: (kv[0] not in failed, -abs(kv[1].get("delta", 0.0))),
        )
        for dim, info in ranked[:10]:
            delta = float(info.get("delta", 0.0))
            if dim in failed or abs(delta) > 0.001:
                selected[dim] = {
                    "before": round(float(info.get("before", 0.0)), 4),
                    "after": round(float(info.get("after", 0.0)), 4),
                    "delta": round(delta, 4),
                }
        return selected

    @staticmethod
    def _compact_question_specific_failures(
        failures: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        compact: list[dict[str, Any]] = []
        for item in failures[:8]:
            compact.append({
                "axis": item.get("axis", ""),
                "item_id": item.get("item_id", ""),
                "missing_elements": list(item.get("missing_elements") or [])[:4],
                "required_terms": list(item.get("required_terms") or [])[:4],
                "required_observables": list(item.get("required_observables") or [])[:4],
                "criterion": Memory._compact_text(str(item.get("criterion", "")), 180),
            })
        return compact

    @staticmethod
    def _failure_signature(
        failed_dims: list[str],
        qspec_failures: list[dict[str, Any]],
    ) -> list[str]:
        signature = list(failed_dims)
        for item in qspec_failures:
            axis = str(item.get("axis") or "unknown")
            item_id = str(item.get("item_id") or "")
            signature.append(f"question_specific:{axis}")
            if item_id:
                signature.append(f"question_specific:{axis}:{item_id}")
        return list(dict.fromkeys(signature))

    def _refresh_rewrite_summary(self, paper_id: str) -> None:
        records = self.query(
            category="rewrite_pattern",
            paper_id=paper_id,
            limit=self.max_rewrite_records_for_summary,
        )
        if not records:
            return

        grouped: dict[str, dict[str, Any]] = {}
        for record in records:
            tags = record.data.get("failure_signature") or record.data.get("failed_dims", [])
            key = "|".join(tags[:4]) if tags else "unknown"
            bucket = grouped.setdefault(key, {
                "failure_signature": tags[:6],
                "count": 0,
                "effective_count": 0,
                "delta_sum": 0.0,
                "best_delta": -math.inf,
                "best_rewrite_type": "",
                "example_after": "",
                "qspec_axes": [],
            })
            delta = float(record.data.get("delta", 0.0))
            bucket["count"] += 1
            bucket["delta_sum"] += delta
            if record.data.get("effective"):
                bucket["effective_count"] += 1
            if delta > bucket["best_delta"]:
                bucket["best_delta"] = delta
                bucket["best_rewrite_type"] = record.data.get("rewrite_type", "")
                bucket["example_after"] = record.data.get("text_after", "")
            for item in record.data.get("question_specific_failures", []):
                axis = item.get("axis")
                if axis and axis not in bucket["qspec_axes"]:
                    bucket["qspec_axes"].append(axis)

        patterns = []
        for bucket in grouped.values():
            count = max(1, bucket["count"])
            patterns.append({
                "failure_signature": bucket["failure_signature"],
                "count": bucket["count"],
                "effective_count": bucket["effective_count"],
                "avg_delta": round(bucket["delta_sum"] / count, 4),
                "best_delta": round(bucket["best_delta"], 4),
                "best_rewrite_type": bucket["best_rewrite_type"],
                "qspec_axes": bucket["qspec_axes"][:4],
                "example_after": self._compact_text(bucket["example_after"], 180),
            })
        patterns.sort(key=lambda p: (-p["effective_count"], -p["best_delta"]))

        summary = MemoryRecord(
            record_id=f"rw_summary_{_safe_record_fragment(paper_id)}",
            category="rewrite_summary",
            paper_id=paper_id,
            data={
                "pattern_count": len(patterns),
                "record_count": len(records),
                "top_patterns": patterns[:20],
            },
            score=max((p["best_delta"] for p in patterns), default=0.0),
            tags=["rewrite_summary"],
        )
        self.save(summary)
