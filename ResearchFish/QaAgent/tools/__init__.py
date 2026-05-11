"""
tools – Agent 工具集
====================
提供给 Agent Loop 使用的工具函数。

工具列表:
  - graph_reader              : 从磁盘加载知识图谱
  - subgraph_sampler          : 多策略子图采样
  - question_generator        : 根据子图 + 文法反向生成问题
  - rule_filter               : 规则过滤不合格问题
  - rewriter                  : LLM 改写使问题流畅自然
  - fs_tools                  : 文件系统终端工具（list_dir / read_file / grep / find）
  - quantitative_data_tools   : 定量数据分析工具（PDB / UniProt / GEO 等公共数据库）
  - dimension_profiler        : 维度分布感知工具（客观数据，供 LLM 自主推理论文类型）
"""

from .graph_reader import GraphReader
from .subgraph_sampler import SubgraphSampler
from .question_generator import QuestionGenerator
from .rule_filter import RuleFilter
from .rewriter import Rewriter
from .fs_tools import FileSystemTool, FsResult
from .dimension_profiler import DimensionProfiler, DimensionProfile
from .quantitative_data_tools import (
    QuantitativeDataTool,
    QuantitativeFeature,
    DataQueryResult,
    StructureMetadata,
    extract_dataset_refs_from_graph,
    build_quantitative_context,
)

__all__ = [
    "GraphReader",
    "SubgraphSampler",
    "QuestionGenerator",
    "RuleFilter",
    "Rewriter",
    "FileSystemTool",
    "FsResult",
    # 维度分布感知
    "DimensionProfiler",
    "DimensionProfile",
    # 定量数据分析
    "QuantitativeDataTool",
    "QuantitativeFeature",
    "DataQueryResult",
    "StructureMetadata",
    "extract_dataset_refs_from_graph",
    "build_quantitative_context",
]
