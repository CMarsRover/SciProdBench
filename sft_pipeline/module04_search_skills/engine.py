"""
SearchEngine：Module 04 的主引擎，串联所有搜索流程。

处理逻辑：
1. 遍历 query_tasks["query_trees"]
2. 对每个 query_tree 遍历 subtasks
3. 对每个 subtask 遍历 queries
4. 调用 SearchDispatcher.dispatch() 执行搜索
5. 将结果附加元信息后追加到 search_results 列表
6. 统计 total_queries_executed、failed_queries 等
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from .config import SearchConfig
from .dispatcher import SearchDispatcher

logger = logging.getLogger(__name__)

ENGINE_VERSION = "0.1.0"


class SearchEngine:
    """搜索引擎主类。

    Usage::

        config = SearchConfig(provider="mock")
        engine = SearchEngine(config)

        # 字典接口
        results = engine.search(query_tasks_dict)

        # 文件接口
        output_path = engine.search_file(Path("sft_pipeline/sft/paper_id"))
    """

    def __init__(self, config: SearchConfig | None = None) -> None:
        self.config = config or SearchConfig(provider="mock")
        self._dispatcher = SearchDispatcher(self.config)

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def search(self, query_tasks: dict) -> dict:
        """接收 query_tasks 字典，返回 search_results 字典。

        Args:
            query_tasks: Module 03 输出的 query_tasks.json 内容

        Returns:
            符合 search_results.json schema 的字典
        """
        paper_id = query_tasks.get("paper_id", "unknown")
        source_file = query_tasks.get("source_file", "query_tasks.json")
        query_trees = query_tasks.get("query_trees", [])

        search_results: list[dict] = []
        total_queries = 0
        failed_queries = 0

        for tree in query_trees:
            seed_id = tree.get("seed_id", "")
            subtasks = tree.get("subtasks", [])

            for subtask in subtasks:
                subtask_id = subtask.get("subtask_id", "")
                ref_ids = subtask.get("ref_ids", [])
                queries = subtask.get("queries", [])

                for query in queries:
                    query_id = query.get("query_id", "")
                    query_type = query.get("query_type", "semantic")
                    query_text = query.get("query_text", "")

                    total_queries += 1
                    result_entry = self._execute_query(
                        seed_id=seed_id,
                        subtask_id=subtask_id,
                        ref_ids=ref_ids,
                        query_id=query_id,
                        query_type=query_type,
                        query_text=query_text,
                    )

                    if result_entry["search_status"] == "failed":
                        failed_queries += 1

                    search_results.append(result_entry)

                    # 请求间隔（避免限流）
                    if self.config.request_interval_ms > 0:
                        time.sleep(self.config.request_interval_ms / 1000.0)

        total_results = sum(
            len(r["results"]) for r in search_results if r["search_status"] == "success"
        )
        avg_results = (
            round(total_results / total_queries,
                  1) if total_queries > 0 else 0.0
        )

        return {
            "schema_version": "0.1.0",
            "paper_id": paper_id,
            "source_file": source_file,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "generation_meta": {
                "engine_version": ENGINE_VERSION,
                "search_config": self.config.to_dict(),
                "stats": {
                    "total_queries_executed": total_queries,
                    "total_results_collected": total_results,
                    "failed_queries": failed_queries,
                    "avg_results_per_query": avg_results,
                },
            },
            "search_results": search_results,
        }

    def search_file(
        self,
        input_dir: Path,
        output_path: Path | None = None,
    ) -> Path:
        """文件级接口：读取 query_tasks.json，写出 search_results.json。

        Args:
            input_dir: 包含 query_tasks.json 的目录
            output_path: 输出文件路径；默认写到 input_dir/search_results.json

        Returns:
            实际写出的文件路径
        """
        input_dir = Path(input_dir)
        input_file = input_dir / "query_tasks.json"

        if not input_file.exists():
            raise FileNotFoundError(f"未找到 query_tasks.json：{input_file}")

        logger.info("读取 query_tasks.json：%s", input_file)
        with open(input_file, encoding="utf-8") as f:
            query_tasks = json.load(f)

        results = self.search(query_tasks)

        if output_path is None:
            output_path = input_dir / "search_results.json"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        stats = results["generation_meta"]["stats"]
        logger.info(
            "搜索完成：%d 条查询，%d 条结果，%d 条失败 → %s",
            stats["total_queries_executed"],
            stats["total_results_collected"],
            stats["failed_queries"],
            output_path,
        )
        return output_path

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _execute_query(
        self,
        seed_id: str,
        subtask_id: str,
        ref_ids: list[str],
        query_id: str,
        query_type: str,
        query_text: str,
    ) -> dict:
        """执行单条查询，返回带元信息的结果条目。"""
        try:
            hits = self._dispatcher.dispatch(query_text, query_type)
            return {
                "seed_id": seed_id,
                "subtask_id": subtask_id,
                "ref_ids": ref_ids,
                "query_id": query_id,
                "query_type": query_type,
                "query_text": query_text,
                "provider": self.config.provider,
                "search_status": "success",
                "error_message": None,
                "results": hits,
            }
        except Exception as exc:
            logger.warning("查询失败 [%s]：%s", query_id, exc)
            return {
                "seed_id": seed_id,
                "subtask_id": subtask_id,
                "ref_ids": ref_ids,
                "query_id": query_id,
                "query_type": query_type,
                "query_text": query_text,
                "provider": self.config.provider,
                "search_status": "failed",
                "error_message": str(exc),
                "results": [],
            }
