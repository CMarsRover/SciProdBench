"""
JudgeEngine：Module 05 的主引擎，串联所有判定流程。

处理逻辑：
  Step 1：重建树状索引
    - 将 search_results 平铺列表按 seed_id -> subtask_id -> query_id 分组
    - 从 enriched_bundle 构建 ref_id -> ref_info 字典（含 label / doi / title / abstract）

  Step 2：对每个 subtask 执行判定
    - 收集该 subtask 下所有 query 的全部 results（去重，按 rank 排序）
    - 对 subtask.ref_ids 中的每个 ref_id：
        1. 调用 RefMatcher 判断是否命中（DOI 精确匹配 + 标题相似度）
        2. 根据 ref.label 执行不同策略
    - 收集 extra_hits（未被匹配到任何 ref_id 的 hit，top-N 条）

  Step 3：组装输出
    - 将判定结果按树状结构组装为 judged_results.json
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .config import JudgeConfig
from .fetcher import AbstractFetcher, MockAbstractFetcher
from .matcher import RefMatcher

logger = logging.getLogger(__name__)

ENGINE_VERSION = "0.1.0"


# ---------------------------------------------------------------------------
# 统计计数器
# ---------------------------------------------------------------------------

class _Stats:
    """运行时统计。"""

    def __init__(self) -> None:
        self.total_seeds: int = 0
        self.total_subtasks: int = 0
        self.core_must_find_total: int = 0
        self.core_must_find_found: int = 0
        self.core_must_find_missing: int = 0
        self.optional_enhance_found: int = 0
        self.optional_enhance_dropped: int = 0
        self.extra_hits_collected: int = 0
        self.extra_hits_abstract_fetched: int = 0
        self.abstract_fetch_stats: dict[str, int] = defaultdict(int)

    def to_dict(self) -> dict:
        return {
            "total_seeds": self.total_seeds,
            "total_subtasks": self.total_subtasks,
            "core_must_find_total": self.core_must_find_total,
            "core_must_find_found": self.core_must_find_found,
            "core_must_find_missing": self.core_must_find_missing,
            "optional_enhance_found": self.optional_enhance_found,
            "optional_enhance_dropped": self.optional_enhance_dropped,
            "extra_hits_collected": self.extra_hits_collected,
            "extra_hits_abstract_fetched": self.extra_hits_abstract_fetched,
            "abstract_fetch_stats": dict(self.abstract_fetch_stats),
        }


# ---------------------------------------------------------------------------
# JudgeEngine
# ---------------------------------------------------------------------------

class JudgeEngine:
    """判定引擎主类。

    Usage::

        config = JudgeConfig(mock=True)
        engine = JudgeEngine(config)

        # 字典接口
        result = engine.judge(search_results_dict, enriched_bundle_dict)

        # 文件接口
        output_path = engine.judge_file(Path("sft_pipeline/sft/paper_id"))
    """

    def __init__(self, config: Optional[JudgeConfig] = None) -> None:
        self.config = config or JudgeConfig()
        self._matcher = RefMatcher(
            title_sim_threshold=self.config.title_sim_threshold
        )
        if self.config.mock:
            self._fetcher: AbstractFetcher = MockAbstractFetcher(self.config)
        else:
            self._fetcher = AbstractFetcher(self.config)

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def judge(
        self,
        search_results: dict,
        enriched_bundle: dict,
        query_tasks: Optional[dict] = None,
    ) -> dict:
        """接收两个（或三个）dict，返回 judged_results dict。

        Args:
            search_results:   Module 04 输出的 search_results.json 内容
            enriched_bundle:  Module 01 输出的 enriched_bundle.json 内容
            query_tasks:      Module 03 输出的 query_tasks.json 内容（可选）。
                              提供时，subtask 的 level / parent_id / eu_alignment /
                              description / cluster_certainty 以及 seed 的
                              main_query / query_style 将被透传到输出中。

        Returns:
            符合 judged_results.json schema 的字典
        """
        paper_id = enriched_bundle.get("paper_id", "unknown")

        # Step 1：重建索引
        ref_index = self._build_ref_index(enriched_bundle)
        subtask_hits = self._build_subtask_hits(search_results)
        query_tree_index = self._build_query_tree_index(search_results)

        # 可选：从 query_tasks.json 构建 subtask 元数据索引
        subtask_meta = self._build_subtask_meta_index(
            query_tasks) if query_tasks else {}

        total_seeds = len(query_tree_index)
        total_refs = len(ref_index)
        logger.info(
            "paper_id=%s | seeds=%d | refs=%d | extra_hits_per_subtask=%d | mock=%s | "
            "query_tasks=%s",
            paper_id, total_seeds, total_refs,
            self.config.extra_hits_per_subtask, self.config.mock,
            "yes" if query_tasks else "no",
        )

        # Step 2 & 3：遍历 query_trees，执行判定
        judged_results = []
        stats = _Stats()

        for seed_idx, tree in enumerate(query_tree_index.values(), 1):
            logger.info(
                "[%d/%d] 处理 seed: %s (%d subtasks)",
                seed_idx, total_seeds,
                tree["seed_id"], len(tree["subtasks"]),
            )
            judged_tree = self._judge_tree(
                tree=tree,
                ref_index=ref_index,
                subtask_hits=subtask_hits,
                subtask_meta=subtask_meta,
                stats=stats,
            )
            judged_results.append(judged_tree)
            stats.total_seeds += 1

        logger.info(
            "判定完成 | Core_Must_Find: %d found / %d missing | "
            "Optional_Enhance: %d found / %d dropped | "
            "extra_hits: %d collected / %d with abstract",
            stats.core_must_find_found, stats.core_must_find_missing,
            stats.optional_enhance_found, stats.optional_enhance_dropped,
            stats.extra_hits_collected, stats.extra_hits_abstract_fetched,
        )

        # 组装顶层输出
        return {
            "schema_version": "0.1.0",
            "paper_id": paper_id,
            "source_files": {
                "search_results": search_results.get("source_file", "search_results.json"),
                "enriched_bundle": "enriched_bundle.json",
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "generation_meta": {
                "engine_version": ENGINE_VERSION,
                "config": self.config.to_dict(),
                "stats": stats.to_dict(),
            },
            "judged_results": judged_results,
        }

    def judge_file(
        self,
        input_dir: Path,
        output_path: Optional[Path] = None,
    ) -> Path:
        """文件级接口：读取 search_results.json + enriched_bundle.json（+ 可选 query_tasks.json），
        写出 judged_results.json。

        Args:
            input_dir:   包含 search_results.json 和 enriched_bundle.json 的目录；
                         若同目录下存在 query_tasks.json，则自动读取以透传层级元数据。
            output_path: 输出路径（默认写到 input_dir/judged_results.json）

        Returns:
            输出文件路径
        """
        input_dir = Path(input_dir)
        search_results_path = input_dir / "search_results.json"
        enriched_bundle_path = input_dir / "enriched_bundle.json"
        query_tasks_path = input_dir / "query_tasks.json"

        if not search_results_path.exists():
            raise FileNotFoundError(
                f"search_results.json 不存在：{search_results_path}"
            )
        if not enriched_bundle_path.exists():
            raise FileNotFoundError(
                f"enriched_bundle.json 不存在：{enriched_bundle_path}"
            )

        logger.info("读取 search_results: %s", search_results_path)
        search_results = json.loads(
            search_results_path.read_text(encoding="utf-8")
        )

        logger.info("读取 enriched_bundle: %s", enriched_bundle_path)
        enriched_bundle = json.loads(
            enriched_bundle_path.read_text(encoding="utf-8")
        )

        # 可选：读取 query_tasks.json 以透传 L1/L2 层级元数据
        query_tasks = None
        if query_tasks_path.exists():
            logger.info("读取 query_tasks: %s", query_tasks_path)
            query_tasks = json.loads(
                query_tasks_path.read_text(encoding="utf-8")
            )
        else:
            logger.debug("query_tasks.json 不存在，降级为无元数据模式：%s", query_tasks_path)

        result = self.judge(search_results, enriched_bundle, query_tasks)

        if output_path is None:
            output_path = input_dir / "judged_results.json"
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("judged_results 已写出：%s", output_path)
        return output_path

    # ------------------------------------------------------------------
    # 内部：重建索引
    # ------------------------------------------------------------------

    @staticmethod
    def _build_ref_index(enriched_bundle: dict) -> dict:
        """从 enriched_bundle 构建 ref_id -> ref_info 字典。"""
        index: dict = {}
        for ref in enriched_bundle.get("references", []):
            ref_id = ref.get("ref_id")
            if ref_id:
                index[ref_id] = ref
        return index

    @staticmethod
    def _build_subtask_hits(search_results: dict) -> dict:
        """将 search_results 平铺列表按 subtask_id 分组，收集所有 hits（附带 query_id）。

        返回：subtask_id -> list of hit（每条 hit 附加 query_id 字段）
        """
        subtask_hits: dict = defaultdict(list)
        for entry in search_results.get("search_results", []):
            subtask_id = entry.get("subtask_id", "")
            query_id = entry.get("query_id", "")
            for hit in entry.get("results", []):
                # 附加 query_id，方便后续记录命中来源
                hit_with_qid = dict(hit)
                hit_with_qid["query_id"] = query_id
                subtask_hits[subtask_id].append(hit_with_qid)
        return dict(subtask_hits)

    @staticmethod
    def _build_query_tree_index(search_results: dict) -> dict:
        """从 search_results 重建树状索引：seed_id -> tree_info。

        tree_info 结构：
          {
            "seed_id": str,
            "subtasks": {
              subtask_id: {
                "subtask_id": str,
                "ref_ids": list[str],
                "queries": list[query_entry]
              }
            }
          }
        """
        trees: dict = {}
        for entry in search_results.get("search_results", []):
            seed_id = entry.get("seed_id", "")
            subtask_id = entry.get("subtask_id", "")

            if seed_id not in trees:
                trees[seed_id] = {
                    "seed_id": seed_id,
                    "subtasks": {},
                }

            if subtask_id not in trees[seed_id]["subtasks"]:
                trees[seed_id]["subtasks"][subtask_id] = {
                    "subtask_id": subtask_id,
                    "ref_ids": list(entry.get("ref_ids", [])),
                    "queries": [],
                }

            # 收集 query 信息
            trees[seed_id]["subtasks"][subtask_id]["queries"].append({
                "query_id": entry.get("query_id", ""),
                "query_type": entry.get("query_type", ""),
                "query_text": entry.get("query_text", ""),
                "search_status": entry.get("search_status", ""),
                "result_count": len(entry.get("results", [])),
            })

        return trees

    @staticmethod
    def _build_subtask_meta_index(query_tasks: dict) -> dict:
        """从 query_tasks.json 构建元数据索引。

        返回两类键：
          - ``"__seed__{seed_id}"``  → seed 级元数据（main_query / query_style）
          - ``"{subtask_id}"``       → subtask 级元数据
                                       （level / parent_id / eu_alignment /
                                        description / cluster_certainty）
        """
        index: dict = {}
        for tree in query_tasks.get("query_trees", []):
            seed_id = tree.get("seed_id", "")
            # seed 级元数据
            index[f"__seed__{seed_id}"] = {
                "main_query": tree.get("main_query", ""),
                "query_style": tree.get("query_style", ""),
            }
            # subtask 级元数据
            for subtask in tree.get("subtasks", []):
                subtask_id = subtask.get("subtask_id", "")
                if subtask_id:
                    index[subtask_id] = {
                        "level": subtask.get("level", 1),
                        "parent_id": subtask.get("parent_id", None),
                        "eu_alignment": subtask.get("eu_alignment", []),
                        "description": subtask.get("description", ""),
                        "cluster_certainty": subtask.get("cluster_certainty", {}),
                    }
        return index

    # ------------------------------------------------------------------
    # 内部：判定逻辑
    # ------------------------------------------------------------------

    def _judge_tree(
        self,
        tree: dict,
        ref_index: dict,
        subtask_hits: dict,
        subtask_meta: dict,
        stats: _Stats,
    ) -> dict:
        """对一棵 query_tree 执行判定，返回 judged_tree dict。"""
        seed_id = tree["seed_id"]
        judged_subtasks = []

        # 从 subtask_meta 中取 seed 级元数据（若有）
        seed_meta = subtask_meta.get(f"__seed__{seed_id}", {})

        n_subtasks = len(tree["subtasks"])
        for sub_idx, (subtask_id, subtask) in enumerate(tree["subtasks"].items(), 1):
            n_refs = len(subtask.get("ref_ids", []))
            n_hits = len(subtask_hits.get(subtask_id, []))
            logger.info(
                "  subtask [%d/%d] %s | refs=%d hits=%d",
                sub_idx, n_subtasks, subtask_id, n_refs, n_hits,
            )
            judged_subtask = self._judge_subtask(
                subtask=subtask,
                hits=subtask_hits.get(subtask_id, []),
                ref_index=ref_index,
                subtask_meta=subtask_meta,
                stats=stats,
            )
            judged_subtasks.append(judged_subtask)
            stats.total_subtasks += 1

        result: dict = {"seed_id": seed_id}
        # 透传 seed 级元数据（若有）
        if seed_meta.get("main_query"):
            result["main_query"] = seed_meta["main_query"]
        if seed_meta.get("query_style"):
            result["query_style"] = seed_meta["query_style"]
        result["subtasks"] = judged_subtasks
        return result

    def _judge_subtask(
        self,
        subtask: dict,
        hits: list,
        ref_index: dict,
        subtask_meta: dict,
        stats: _Stats,
    ) -> dict:
        """对一个 subtask 执行判定。

        三条规则：
          Core_Must_Find  → 无论命中与否，保留，注入 enriched_bundle abstract
          Optional_Enhance → 命中保留，未命中丢弃
          extra_hits      → 收集 top-N 条未被匹配的 hit，召回 abstract
        """
        subtask_id = subtask["subtask_id"]
        ref_ids = subtask.get("ref_ids", [])

        # 从 subtask_meta 中取该 subtask 的层级元数据（若有）
        meta = subtask_meta.get(subtask_id, {})

        # 去重 hits（按 url 去重，保留 rank 最小的）
        deduped_hits = self._dedup_hits(hits)

        ref_judgments = []
        matched_urls: set = set()  # 记录已被 ref 匹配的 hit URL

        for ref_id in ref_ids:
            ref = ref_index.get(ref_id)
            if ref is None:
                logger.debug("ref_id %s 在 enriched_bundle 中不存在，跳过", ref_id)
                continue

            label = ref.get("label", "")
            matched_hit = self._matcher.match(ref, deduped_hits)

            if label == "Core_Must_Find":
                stats.core_must_find_total += 1
                if matched_hit:
                    stats.core_must_find_found += 1
                    matched_urls.add(matched_hit.get("url", ""))
                    match_status = "found"
                else:
                    stats.core_must_find_missing += 1
                    match_status = "missing"

                ref_judgments.append(
                    self._build_ref_judgment(
                        ref=ref,
                        match_status=match_status,
                        matched_hit=matched_hit,
                    )
                )

            elif label == "Optional_Enhance":
                if matched_hit:
                    stats.optional_enhance_found += 1
                    matched_urls.add(matched_hit.get("url", ""))
                    ref_judgments.append(
                        self._build_ref_judgment(
                            ref=ref,
                            match_status="found",
                            matched_hit=matched_hit,
                        )
                    )
                else:
                    stats.optional_enhance_dropped += 1
                    # 未命中，直接丢弃

            else:
                # 未知 label，按 Optional_Enhance 策略处理
                logger.debug("未知 label %r，按 Optional_Enhance 处理", label)
                if matched_hit:
                    matched_urls.add(matched_hit.get("url", ""))
                    ref_judgments.append(
                        self._build_ref_judgment(
                            ref=ref,
                            match_status="found",
                            matched_hit=matched_hit,
                        )
                    )

        # 收集 extra_hits
        extra_hits = self._collect_extra_hits(
            hits=deduped_hits,
            matched_urls=matched_urls,
            stats=stats,
        )

        result: dict = {"subtask_id": subtask_id}
        # 透传层级元数据（若有）；无 query_tasks 时使用默认值
        result["level"] = meta.get("level", 1)
        result["parent_id"] = meta.get("parent_id", None)
        if meta.get("eu_alignment") is not None:
            result["eu_alignment"] = meta["eu_alignment"]
        if meta.get("description") is not None:
            result["description"] = meta["description"]
        if meta.get("cluster_certainty") is not None:
            result["cluster_certainty"] = meta["cluster_certainty"]
        result["ref_judgments"] = ref_judgments
        result["extra_hits"] = extra_hits
        result["queries"] = subtask.get("queries", [])
        return result

    @staticmethod
    def _dedup_hits(hits: list) -> list:
        """按 URL 去重，保留 rank 最小的 hit。"""
        seen: dict = {}
        for hit in hits:
            url = hit.get("url", "")
            rank = hit.get("rank", 999999)
            if url not in seen or rank < seen[url].get("rank", 999999):
                seen[url] = hit
        # 按 rank 排序
        return sorted(seen.values(), key=lambda h: h.get("rank", 999999))

    @staticmethod
    def _build_ref_judgment(
        ref: dict,
        match_status: str,
        matched_hit: Optional[dict],
    ) -> dict:
        """组装单条 ref_judgment dict。"""
        return {
            "ref_id": ref.get("ref_id"),
            "label": ref.get("label"),
            "citation_type": ref.get("citation_type"),
            "composite_weight": ref.get("composite_weight"),
            "aligned_eu_ids": ref.get("aligned_eu_ids", []),
            "match_status": match_status,
            "matched_query_id": matched_hit.get("query_id") if matched_hit else None,
            "matched_hit_rank": matched_hit.get("rank") if matched_hit else None,
            "matched_hit_title": matched_hit.get("title") if matched_hit else None,
            "matched_hit_url": matched_hit.get("url") if matched_hit else None,
            "title": ref.get("title"),
            "doi": ref.get("doi"),
            "abstract": ref.get("abstract"),
            "citation_context": ref.get("citation_context"),
        }

    def _collect_extra_hits(
        self,
        hits: list,
        matched_urls: set,
        stats: _Stats,
    ) -> list:
        """收集 extra_hits：未被任何 ref 匹配的 hit，取 top-N 条，召回 abstract。"""
        unmatched = [
            h for h in hits
            if h.get("url", "") not in matched_urls
        ]
        extra = unmatched[: self.config.extra_hits_per_subtask]
        stats.extra_hits_collected += len(extra)

        result = []
        for i, hit in enumerate(extra, 1):
            title = hit.get("title", "")
            url = hit.get("url", "")
            logger.info(
                "    extra_hit [%d/%d] 召回 abstract: %s",
                i, len(extra), title[:60] or url[:60],
            )
            abstract, source = self._fetcher.fetch(title=title, url=url)
            if abstract:
                stats.extra_hits_abstract_fetched += 1
                logger.info("      → %s (%.0f chars)", source, len(abstract))
            else:
                logger.info("      → failed")
            stats.abstract_fetch_stats[source] += 1

            result.append({
                "source_query_id": hit.get("query_id"),
                "hit_rank": hit.get("rank"),
                "title": title,
                "url": url,
                "snippet": hit.get("snippet"),
                "abstract": abstract,
                "abstract_source": source,
                "abstract_fetch_confidence": 1.0 if abstract else 0.0,
            })

        return result
