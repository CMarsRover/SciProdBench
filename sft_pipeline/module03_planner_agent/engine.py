"""PlannerEngine — Module 03 主引擎。

串联流程：遍历种子 → 分簇 → 生成主查询 → 构建子任务 → 组装输出。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .clustering import ClusterResult, ReferenceClustering
from .config import PlannerConfig
from .llm_interface import (
    EmbeddingReranker,
    GraphRanker,
    LLMInterface,
    MockLLM,
    NoopRanker,
    NoopReranker,
    OpenAICompatibleLLM,
)
from .prompts import (
    MAIN_QUERY_SYSTEM,
    MAIN_QUERY_USER,
    SEMANTIC_QUERY_SYSTEM,
    SEMANTIC_QUERY_USER,
    format_eu_block,
    format_subtasks_block,
)
from .query_builder import KeywordQueryBuilder

logger = logging.getLogger(__name__)


class PlannerEngine:
    """规划与查询生成引擎。"""

    def __init__(
        self,
        config: PlannerConfig | None = None,
        llm: LLMInterface | None = None,
        reranker: EmbeddingReranker | None = None,
        graph_ranker: GraphRanker | None = None,
    ):
        self._config = config or PlannerConfig()
        self._llm = llm  # 延迟初始化
        self._reranker = reranker or NoopReranker()
        self._graph_ranker = graph_ranker or NoopRanker()
        self._clustering = ReferenceClustering(self._config)
        self._kw_builder = KeywordQueryBuilder(self._config)

    def _get_llm(self) -> LLMInterface:
        """延迟初始化 LLM 实例。"""
        if self._llm is None:
            self._llm = OpenAICompatibleLLM(config=self._config.llm_config)
        return self._llm

    # ── 公共 API ─────────────────────────────────────────

    def plan(self, sample_plan: dict, enriched_bundle: dict) -> dict:
        """接收 sample_plan 和 enriched_bundle，返回 query_tasks。"""
        seeds = sample_plan.get("seeds", [])
        paper_id = sample_plan.get("paper_id", "unknown")

        # 构建 ref_id → feature_text 映射（title + abstract）
        ref_contexts = self._build_ref_contexts(enriched_bundle)

        query_trees: list[dict] = []
        total_stats = {
            "total_query_trees": 0,
            "total_subtasks": 0,
            "total_queries": 0,
            "l1_subtasks": 0,
            "l2_subtasks": 0,
            "llm_calls": 0,
            "avg_queries_per_seed": 0.0,
        }

        for seed in seeds:
            tree = self._process_seed(seed, ref_contexts)
            query_trees.append(tree)
            stats = tree.get("tree_stats", {})
            total_stats["total_query_trees"] += 1
            total_stats["total_subtasks"] += stats.get("total_subtasks", 0)
            total_stats["total_queries"] += stats.get("total_queries", 0)
            total_stats["l1_subtasks"] += stats.get("l1_count", 0)
            total_stats["l2_subtasks"] += stats.get("l2_count", 0)
            total_stats["llm_calls"] += stats.get("llm_calls", 0)

        if total_stats["total_query_trees"] > 0:
            total_stats["avg_queries_per_seed"] = round(
                total_stats["total_queries"] /
                total_stats["total_query_trees"], 1
            )

        return {
            "schema_version": "0.4.0",
            "paper_id": paper_id,
            "source_file": "sample_plan.json",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "generation_meta": {
                "engine_version": "0.2.0",
                "llm_config": {
                    "provider": self._config.llm_config.provider,
                    "model": self._config.llm_config.model,
                    "temperature": self._config.llm_config.temperature,
                },
                "config": {
                    "max_depth": self._config.max_depth,
                    "distance_threshold": self._config.distance_threshold,
                    "certainty_threshold": self._config.certainty_threshold,
                    "tfidf_max_features": self._config.tfidf_max_features,
                    "keyword_top_k": self._config.keyword_top_k,
                    "max_keyword_queries": self._config.max_keyword_queries,
                    "max_semantic_queries": self._config.max_semantic_queries,
                },
                "stats": total_stats,
            },
            "query_trees": query_trees,
        }

    def plan_file(
        self, input_dir: Path, output_path: Path | None = None
    ) -> Path:
        """文件级接口：读取 sample_plan.json 和 enriched_bundle.json。"""
        input_dir = Path(input_dir)
        sp_path = input_dir / "sample_plan.json"
        eb_path = input_dir / "enriched_bundle.json"

        with open(sp_path, "r", encoding="utf-8") as f:
            sample_plan = json.load(f)
        with open(eb_path, "r", encoding="utf-8") as f:
            enriched_bundle = json.load(f)

        result = self.plan(sample_plan, enriched_bundle)

        out = output_path or (input_dir / "query_tasks.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        return out

    # ── 内部方法 ─────────────────────────────────────────

    def _build_ref_contexts(self, enriched_bundle: dict) -> dict[str, str]:
        """从 enriched_bundle 构建 {ref_id: feature_text} 映射。

        使用 title + abstract 作为特征文本，信息量远大于 citation_context，
        可显著提升 TF-IDF 分簇质量和 LLM prompt 的关键词上下文质量。
        """
        result: dict[str, str] = {}
        for ref in enriched_bundle.get("references", []):
            rid = ref.get("ref_id", "")
            if not rid:
                continue
            title = ref.get("title", "")
            abstract = ref.get("abstract", "")
            # title + abstract 作为特征文本
            feature_text = f"{title} {abstract}".strip() if abstract else title
            result[rid] = feature_text
        return result

    def _resolve_query_style(self, strategy_tags: list[str]) -> str:
        """根据 strategy_tags 确定 query_style。"""
        mapping = self._config.style_mapping
        for tag in strategy_tags:
            if tag in mapping:
                return mapping[tag]
        return "multi_hop_reasoning"

    def _process_seed(
        self, seed: dict, ref_contexts: dict[str, str]
    ) -> dict:
        """处理单个种子：分簇 → 主查询 → 子任务 → 查询树。"""
        seed_id = seed["seed_id"]
        eu_nodes = seed.get("eu_nodes", [])
        refs = seed.get("references", [])
        strategy_tags = seed.get("strategy_tags", [])
        query_style = self._resolve_query_style(strategy_tags)

        llm_calls = 0

        # 1. 引用分簇
        cr = self._clustering.cluster(refs, ref_contexts, eu_nodes)

        # 2. 主查询生成 (LLM)
        main_query = self._generate_main_query(eu_nodes, query_style)
        llm_calls += 1

        # 3. 构建 L1 子任务（暂不含查询，等待 LLM 批量生成）
        l1_subtasks: list[dict] = []
        eu_by_id = {eu["node_id"]: eu for eu in eu_nodes}
        refs_by_id = {r["ref_id"]: r for r in refs}

        for cluster in cr.clusters:
            subtask_id = f"{seed_id}_L1_{cluster.cluster_id:02d}"
            eu_text = self._get_eu_text_for_cluster(
                cluster.eu_alignment, eu_by_id)

            # 判断是否有低确定性引用需要 L2
            outlier_in_cluster = [
                rid for rid in cluster.ref_ids if rid in cr.outlier_ref_ids
            ]
            needs_reflection = (
                len(outlier_in_cluster) > 0
                and self._config.max_depth >= 2
            )

            # 簇 top 关键词（用于 LLM prompt 上下文，优先 bigram）
            cluster_keywords = self._kw_builder.get_cluster_top_keywords(
                cluster.ref_ids,
                cr.ref_id_order,
                cr.tfidf_matrix,
                cr.feature_names,
                top_k=self._config.keyword_top_k,
            )

            # 簇内引用标题（最多 3 个，提供给 LLM 更丰富的上下文）
            ref_titles = [
                refs_by_id[rid].get("title", "")
                for rid in cluster.ref_ids
                if rid in refs_by_id and refs_by_id[rid].get("title")
            ][:3]

            l1_subtasks.append({
                "subtask_id": subtask_id,
                "level": 1,
                "parent_id": None,
                "eu_alignment": cluster.eu_alignment,
                "cluster_id": cluster.cluster_id,
                "description": "",  # 稍后由 LLM 填充
                "ref_ids": cluster.ref_ids,
                "queries": [],  # 稍后由 LLM 填充
                "cluster_certainty": {
                    "mean": round(cluster.mean_certainty, 3),
                    "min": round(cluster.min_certainty, 3),
                    "outlier_ref_ids": outlier_in_cluster,
                },
                # 临时字段，后续会删除
                "_needs_reflection": needs_reflection,
                "_eu_text": eu_text,
                "_cluster_keywords": cluster_keywords,
                "_ref_titles": ref_titles,
                "_outlier_ref_ids": outlier_in_cluster,
            })

        # 4. 批量生成 keyword + semantic + 反思查询 + 描述 (LLM)
        subtasks_info = []
        for st in l1_subtasks:
            outlier_context = ""
            if st["_needs_reflection"] and st["_outlier_ref_ids"]:
                outlier_titles = [
                    refs_by_id[rid].get("title", "")
                    for rid in st["_outlier_ref_ids"]
                    if rid in refs_by_id
                ]
                outlier_context = (
                    f"These references seem tangentially related: "
                    f"{'; '.join(outlier_titles[:3])}"
                )

            subtasks_info.append({
                "subtask_id": st["subtask_id"],
                "eu_text": st["_eu_text"],
                "cluster_keywords": st["_cluster_keywords"],
                "ref_titles": st["_ref_titles"],
                "needs_reflection": st["_needs_reflection"],
                "outlier_context": outlier_context,
            })

        llm_result = self._generate_semantic_queries(main_query, subtasks_info)
        llm_calls += 1

        # 5. 合并 LLM 结果到子任务
        llm_subtasks_map: dict[str, dict] = {}
        for llm_st in llm_result.get("subtasks", []):
            llm_subtasks_map[llm_st.get("subtask_id", "")] = llm_st

        max_kw = self._config.max_keyword_queries
        max_sem = self._config.max_semantic_queries

        all_subtasks: list[dict] = []
        for st in l1_subtasks:
            sid = st["subtask_id"]
            llm_data = llm_subtasks_map.get(sid, {})

            # 填充描述
            st["description"] = llm_data.get(
                "description", st["_eu_text"][:200])

            # 追加 LLM 生成的 keyword 查询（严格截断）
            for i, kq in enumerate(llm_data.get("keyword_queries", [])[:max_kw]):
                st["queries"].append({
                    "query_id": f"{sid}_kw{i + 1}",
                    "query_type": "keyword",
                    "query_text": kq,
                    "generator": "llm",
                })

            # 追加 LLM 生成的 semantic 查询（严格截断）
            for i, sq in enumerate(llm_data.get("semantic_queries", [])[:max_sem]):
                st["queries"].append({
                    "query_id": f"{sid}_sem{i + 1}",
                    "query_type": "semantic",
                    "query_text": sq,
                    "generator": "llm",
                })

            # 清理临时字段
            needs_reflection = st.pop("_needs_reflection")
            outlier_ref_ids = st.pop("_outlier_ref_ids")
            st.pop("_eu_text")
            st.pop("_cluster_keywords")
            st.pop("_ref_titles")

            all_subtasks.append(st)

            # 6. 构建 L2 子任务
            if needs_reflection:
                reflection_queries = llm_data.get("reflection_queries", [])
                if reflection_queries:
                    l2_id = f"{seed_id}_L2_{st['cluster_id']:02d}"

                    l2_queries: list[dict] = []

                    # L2 keyword 查询：从 LLM 的 reflection 中取（若有 keyword 格式）
                    # 否则用 reflection_queries 的第一条作为 semantic
                    for i, rq in enumerate(reflection_queries[:max_sem]):
                        l2_queries.append({
                            "query_id": f"{l2_id}_sem{i + 1}",
                            "query_type": "semantic",
                            "query_text": rq,
                            "generator": "llm",
                        })

                    l2_subtask = {
                        "subtask_id": l2_id,
                        "level": 2,
                        "parent_id": sid,
                        "eu_alignment": st["eu_alignment"],
                        "cluster_id": st["cluster_id"],
                        "description": f"Supplementary search for outlier references in {sid}",
                        "ref_ids": outlier_ref_ids,
                        "queries": l2_queries,
                        "cluster_certainty": {
                            "mean": round(
                                sum(
                                    cr.clusters[st["cluster_id"]
                                                ].certainty_scores.get(rid, 0)
                                    for rid in outlier_ref_ids
                                ) / max(len(outlier_ref_ids), 1),
                                3,
                            ),
                            "min": round(
                                min(
                                    (
                                        cr.clusters[st["cluster_id"]
                                                    ].certainty_scores.get(rid, 0)
                                        for rid in outlier_ref_ids
                                    ),
                                    default=0,
                                ),
                                3,
                            ),
                            "outlier_ref_ids": outlier_ref_ids,
                        },
                    }
                    all_subtasks.append(l2_subtask)

        # 7. 统计
        l1_count = sum(1 for s in all_subtasks if s["level"] == 1)
        l2_count = sum(1 for s in all_subtasks if s["level"] == 2)
        total_queries = sum(len(s["queries"]) for s in all_subtasks)
        kw_count = sum(
            1 for s in all_subtasks for q in s["queries"] if q["query_type"] == "keyword"
        )
        sem_count = sum(
            1 for s in all_subtasks for q in s["queries"] if q["query_type"] == "semantic"
        )
        all_ref_ids = set()
        l1_ref_ids = set()
        l2_ref_ids = set()
        for s in all_subtasks:
            for rid in s["ref_ids"]:
                all_ref_ids.add(rid)
                if s["level"] == 1:
                    l1_ref_ids.add(rid)
                else:
                    l2_ref_ids.add(rid)

        return {
            "seed_id": seed_id,
            "main_query": main_query,
            "query_style": query_style,
            "subtasks": all_subtasks,
            "tree_stats": {
                "total_subtasks": len(all_subtasks),
                "l1_count": l1_count,
                "l2_count": l2_count,
                "total_queries": total_queries,
                "keyword_queries": kw_count,
                "semantic_queries": sem_count,
                "total_refs_covered": len(all_ref_ids),
                "refs_in_l1": len(l1_ref_ids),
                "refs_in_l2": len(l2_ref_ids - l1_ref_ids),
                "llm_calls": llm_calls,
            },
        }

    # ── LLM 调用封装 ────────────────────────────────────

    def _generate_main_query(
        self, eu_nodes: list[dict], query_style: str
    ) -> str:
        """调用 LLM 生成主查询。"""
        eu_block = format_eu_block(eu_nodes)
        prompt = MAIN_QUERY_USER.format(
            eu_block=eu_block, query_style=query_style)
        llm = self._get_llm()
        result = llm.generate(prompt, system_prompt=MAIN_QUERY_SYSTEM)
        return result.strip().strip('"').strip("'")

    def _generate_semantic_queries(
        self, main_query: str, subtasks_info: list[dict]
    ) -> dict:
        """调用 LLM 批量生成 keyword + semantic + 反思查询。"""
        if not subtasks_info:
            return {"subtasks": []}

        block = format_subtasks_block(subtasks_info)
        prompt = SEMANTIC_QUERY_USER.format(
            main_query=main_query, subtasks_block=block
        )
        llm = self._get_llm()
        return llm.generate_json(prompt, system_prompt=SEMANTIC_QUERY_SYSTEM)

    # ── 辅助方法 ─────────────────────────────────────────

    @staticmethod
    def _get_eu_text_for_cluster(
        eu_alignment: list[str], eu_by_id: dict[str, dict]
    ) -> str:
        """获取簇对齐的 EU 节点文本摘要。"""
        texts: list[str] = []
        for eu_id in eu_alignment:
            eu = eu_by_id.get(eu_id, {})
            text = eu.get("text", "")
            if text:
                texts.append(f"[{eu.get('dimension', '?')}] {text}")
        return " | ".join(texts) if texts else "General research context"

    @staticmethod
    def _format_keyword_queries(subtask_id: str, kw_queries: list[str]) -> list[dict]:
        """[已废弃] 将关键词查询字符串列表格式化为查询对象列表。

        保留仅供向后兼容，新代码中查询由 LLM 直接生成。
        """
        result: list[dict] = []
        for i, q in enumerate(kw_queries):
            result.append({
                "query_id": f"{subtask_id}_kw{i + 1}",
                "query_type": "keyword",
                "query_text": q,
                "generator": "algorithm",
            })
        return result
