"""
quantitative_data_tools.py – 定量数据分析工具
===============================================
为 Agent 提供访问公共数据仓库和执行定量分析的能力。

支持的数据仓库:
  - PDB (Protein Data Bank): 蛋白质结构数据
  - UniProt: 蛋白质序列和功能注释
  - GEO (Gene Expression Omnibus): 基因表达数据
  - NCBI: 核酸序列数据
  - ChEMBL: 化合物生物活性数据

工具能力:
  - parse_dataset_ref: 解析 EU 节点中的数据集引用
  - fetch_structure_metadata: 获取 PDB 结构元数据
  - compute_structural_features: 计算结构定量特征
  - get_analysis_context: 为 LLM 提供定量数据上下文
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from enum import Enum
import urllib.request
import urllib.error
import json


class RepositoryType(str, Enum):
    PDB = "PDB"
    UNIPROT = "UniProt"
    GEO = "GEO"
    NCBI = "NCBI"
    CHEMBL = "ChEMBL"
    ALPHAFOLD = "AlphaFold"


class ComputableType(str, Enum):
    STRUCTURAL = "structural"
    SEQUENCE = "sequence"
    EXPRESSION = "expression"
    GENOMIC = "genomic"
    CHEMICAL = "chemical"


# ── 结果类型 ──────────────────────────────────────────────────

@dataclass
class QuantitativeFeature:
    """单个可计算的定量特征。"""
    name: str
    value: float | str | None
    unit: str = ""
    description: str = ""
    source: str = ""  # e.g., "PDB:6C7H"
    computable: bool = True
    comparison_basis: str = ""  # 用于跨结构比较的基准


@dataclass
class StructureMetadata:
    """PDB 结构元数据。"""
    pdb_id: str
    title: str = ""
    resolution: float | None = None
    method: str = ""  # X-RAY, CRYO-EM, NMR
    release_date: str = ""
    organism: str = ""
    chains: list[str] = field(default_factory=list)
    ligands: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    citation_doi: str = ""

    # 定量特征
    chain_count: int = 0
    residue_count: int = 0
    atom_count: int = 0
    molecular_weight: float | None = None

    def to_features(self) -> list[QuantitativeFeature]:
        """转换为可分析的定量特征列表。"""
        features = []
        if self.resolution is not None:
            features.append(QuantitativeFeature(
                name="resolution",
                value=self.resolution,
                unit="Å",
                description="Crystallographic resolution",
                source=f"PDB:{self.pdb_id}",
                comparison_basis="lower is better",
            ))
        if self.chain_count > 0:
            features.append(QuantitativeFeature(
                name="chain_count",
                value=self.chain_count,
                unit="chains",
                description="Number of protein chains",
                source=f"PDB:{self.pdb_id}",
            ))
        if self.residue_count > 0:
            features.append(QuantitativeFeature(
                name="residue_count",
                value=self.residue_count,
                unit="residues",
                description="Total residue count",
                source=f"PDB:{self.pdb_id}",
            ))
        if self.molecular_weight:
            features.append(QuantitativeFeature(
                name="molecular_weight",
                value=self.molecular_weight,
                unit="Da",
                description="Molecular weight",
                source=f"PDB:{self.pdb_id}",
            ))
        return features

    def to_dict(self) -> dict[str, Any]:
        """转换为字典，便于序列化。"""
        return {
            "pdb_id": self.pdb_id,
            "title": self.title,
            "resolution": self.resolution,
            "method": self.method,
            "organism": self.organism,
            "chains": self.chains,
            "ligands": self.ligands,
            "chain_count": len(self.chains),
        }


@dataclass
class DataQueryResult:
    """数据查询结果。"""
    success: bool
    repository: str
    accession_ids: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    features: list[QuantitativeFeature] = field(default_factory=list)
    entries: list[dict[str, Any]] = field(default_factory=list)
    error: str = ""

    def get_comparable_features(self) -> dict[str, QuantitativeFeature]:
        """获取可用于比较的特征字典。"""
        return {f.name: f for f in self.features if f.computable}

    def to_prompt_context(self) -> str:
        """转换为可注入 LLM prompt 的上下文字符串。"""
        if not self.success:
            return ""

        lines = [
            f"### {self.repository} 数据 ({len(self.accession_ids)} entries)",
            f"Accessions: {', '.join(self.accession_ids[:10])}",
        ]

        # 汇总统计
        if "resolution_stats" in self.metadata:
            rs = self.metadata["resolution_stats"]
            lines.append(f"Resolution: {rs['min']:.2f}-{rs['max']:.2f}Å (avg: {rs['avg']:.2f}Å)")

        if "method_distribution" in self.metadata:
            md = self.metadata["method_distribution"]
            lines.append(f"Methods: {md}")

        if "ligand_summary" in self.metadata:
            ls = self.metadata["ligand_summary"]
            lines.append(f"Ligands: {', '.join(ls[:5])}")

        # 单条目详情（最多3条）
        if self.entries:
            lines.append("")
            lines.append("Entry details:")
            for entry in self.entries[:3]:
                lines.append(f"  - {entry.get('pdb_id', 'N/A')}: {entry.get('title', '')[:60]}...")
                if entry.get('resolution'):
                    lines.append(f"    Resolution: {entry['resolution']}Å, Method: {entry.get('method', 'N/A')}")

        return "\n".join(lines)


# ── 数据仓库 API 封装 ──────────────────────────────────────────

class RepositoryClient:
    """公共数据仓库 API 客户端基类。"""

    TIMEOUT = 10  # 秒

    def _http_get(self, url: str) -> dict | list | None:
        """HTTP GET 请求，返回 JSON。"""
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=self.TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, json.JSONDecodeError, TimeoutError):
            return None


class PDBClient(RepositoryClient):
    """RCSB PDB API 客户端。"""

    BASE_URL = "https://data.rcsb.org/rest/v1/core/entry"

    def fetch_entry(self, pdb_id: str) -> StructureMetadata | None:
        """获取单个 PDB 条目的元数据。"""
        url = f"{self.BASE_URL}/{pdb_id.upper()}"
        data = self._http_get(url)
        if not data:
            return None

        struct = data.get("struct", {})
        exptl = data.get("exptl", [{}])[0] if data.get("exptl") else {}
        refine = data.get("refine", [{}])[0] if data.get("refine") else {}
        container = data.get("rcsb_entry_container_identifiers", {})

        return StructureMetadata(
            pdb_id=pdb_id.upper(),
            title=struct.get("title", ""),
            resolution=refine.get("ls_d_res_high"),
            method=exptl.get("method", ""),
            release_date=data.get("rcsb_accession_info", {}).get("initial_release_date", ""),
            chains=container.get("auth_asym_ids", []),
            ligands=container.get("non_polymer_comp_ids", []),
            keywords=struct.get("pdbx_descriptor", "").split(", ") if struct.get("pdbx_descriptor") else [],
        )

    def fetch_entries(self, pdb_ids: list[str]) -> list[StructureMetadata]:
        """获取多个 PDB 条目。"""
        results = []
        for pdb_id in pdb_ids:
            meta = self.fetch_entry(pdb_id)
            if meta:
                results.append(meta)
        return results


class UniProtClient(RepositoryClient):
    """UniProt API 客户端。"""

    BASE_URL = "https://rest.uniprot.org/uniprotkb"

    def fetch_entry(self, accession: str) -> dict | None:
        """获取 UniProt 条目。"""
        url = f"{self.BASE_URL}/{accession}.json"
        return self._http_get(url)


# ── 主工具类 ──────────────────────────────────────────────────

class QuantitativeDataTool:
    """定量数据分析工具集。

    职责：
    1. 解析 dataset_ref 中的公共数据引用
    2. 获取数据仓库的定量特征
    3. 为 LLM 提供数据上下文（不负责问题生成）

    示例::

        tool = QuantitativeDataTool()

        # 解析 dataset_ref
        dataset_ref = {
            "has_public_data": True,
            "repository": "PDB",
            "accession_id": "6C7H, 4Z08, 5D2T",
            "computable_type": "structural"
        }

        # 获取定量特征
        result = tool.analyze(dataset_ref)

        # 获取可注入 prompt 的上下文
        context = result.to_prompt_context()
    """

    def __init__(self):
        self._pdb_client = PDBClient()
        self._uniprot_client = UniProtClient()

    # ── 解析 ─────────────────────────────────────────────────

    def parse_dataset_ref(self, dataset_ref: dict) -> dict[str, Any]:
        """解析 dataset_ref 字段。

        Returns:
            解析结果字典:
            - has_data: 是否有可用数据
            - repository: 数据仓库类型
            - accessions: 解析后的 accession ID 列表
            - computable_type: 数据类型
            - analysis_capabilities: 该数据类型支持的分析能力
        """
        if not dataset_ref or not isinstance(dataset_ref, dict):
            return {"has_data": False, "accessions": [], "analysis_capabilities": []}

        has_data = str(dataset_ref.get("has_public_data", "")).lower() in ("true", "1", "yes")
        if not has_data:
            return {"has_data": False, "accessions": [], "analysis_capabilities": []}

        repository = str(dataset_ref.get("repository") or "").strip().upper()
        accession_raw = str(dataset_ref.get("accession_id") or "").strip()
        computable_type = str(dataset_ref.get("computable_type") or "").strip().lower()

        # 解析 accession IDs（支持逗号、空格、分号分隔）
        accessions = [a.strip() for a in re.split(r"[,;\s]+", accession_raw) if a.strip()]

        # 根据仓库类型确定分析能力
        capabilities = self._get_capabilities(repository, computable_type)

        return {
            "has_data": True,
            "repository": repository,
            "accessions": accessions,
            "computable_type": computable_type,
            "url_hint": dataset_ref.get("url_hint", ""),
            "analysis_capabilities": capabilities,
        }

    def _get_capabilities(self, repository: str, computable_type: str) -> list[str]:
        """根据数据仓库和类型返回支持的分析能力描述。"""
        caps = {
            "PDB": [
                "分辨率比较分析",
                "实验方法分布统计",
                "配体结合位点分析",
                "链/亚基复杂度分析",
                "构象变化量化(RMSD)",
                "二级结构组成统计",
            ],
            "UNIPROT": [
                "序列长度分析",
                "结构域组成",
                "翻译后修饰统计",
                "亚型比较",
                "保守性分析",
            ],
            "GEO": [
                "表达水平比较",
                "差异表达分析",
                "样本聚类",
                "通路富集分析",
            ],
            "CHEMBL": [
                "IC50/EC50 比较",
                "选择性分析",
                "化合物相似性",
                "靶点活性谱",
            ],
            "NCBI": [
                "序列比对",
                "进化分析",
                "基因组注释",
            ],
        }
        return caps.get(repository, ["基本元数据提取"])

    # ── 数据获取 ─────────────────────────────────────────────

    def analyze(self, dataset_ref: dict, max_entries: int = 10) -> DataQueryResult:
        """分析 dataset_ref 并获取定量特征。

        这是主要入口点。输入 dataset_ref，返回可用于上下文注入的结果。
        """
        parsed = self.parse_dataset_ref(dataset_ref)
        if not parsed["has_data"]:
            return DataQueryResult(
                success=False,
                repository="",
                error="No public data available",
            )

        repository = parsed["repository"]
        accessions = parsed["accessions"][:max_entries]

        if repository == "PDB":
            return self._analyze_pdb(accessions)
        elif repository in ("UNIPROT", "SWISSPROT"):
            return self._analyze_uniprot(accessions)
        else:
            # 通用处理：返回基本信息
            return DataQueryResult(
                success=True,
                repository=repository,
                accession_ids=accessions,
                metadata={
                    "entry_count": len(accessions),
                    "computable_type": parsed["computable_type"],
                    "analysis_capabilities": parsed["analysis_capabilities"],
                },
            )

    def _analyze_pdb(self, pdb_ids: list[str]) -> DataQueryResult:
        """分析 PDB 条目。"""
        entries: list[StructureMetadata] = self._pdb_client.fetch_entries(pdb_ids)
        if not entries:
            return DataQueryResult(
                success=False,
                repository="PDB",
                accession_ids=pdb_ids,
                error="Failed to fetch PDB entries",
            )

        # 收集特征
        all_features: list[QuantitativeFeature] = []
        for entry in entries:
            all_features.extend(entry.to_features())

        # 计算汇总统计
        resolutions = [e.resolution for e in entries if e.resolution]
        methods = [e.method for e in entries if e.method]
        all_ligands = set()
        for e in entries:
            all_ligands.update(e.ligands)

        metadata: dict[str, Any] = {
            "entry_count": len(entries),
        }

        if resolutions:
            metadata["resolution_stats"] = {
                "min": min(resolutions),
                "max": max(resolutions),
                "avg": sum(resolutions) / len(resolutions),
            }

        if methods:
            metadata["method_distribution"] = {m: methods.count(m) for m in set(methods)}

        if all_ligands:
            metadata["ligand_summary"] = sorted(all_ligands)

        return DataQueryResult(
            success=True,
            repository="PDB",
            accession_ids=pdb_ids,
            metadata=metadata,
            features=all_features,
            entries=[e.to_dict() for e in entries],
        )

    def _analyze_uniprot(self, accessions: list[str]) -> DataQueryResult:
        """分析 UniProt 条目。"""
        entries = []
        for acc in accessions:
            data = self._uniprot_client.fetch_entry(acc)
            if data:
                entries.append({
                    "accession": acc,
                    "protein_name": data.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value", ""),
                    "organism": data.get("organism", {}).get("scientificName", ""),
                    "sequence_length": data.get("sequence", {}).get("length", 0),
                })

        return DataQueryResult(
            success=len(entries) > 0,
            repository="UniProt",
            accession_ids=accessions,
            metadata={"entry_count": len(entries)},
            entries=entries,
            error="" if entries else "Failed to fetch UniProt entries",
        )

    # ── 上下文生成 ─────────────────────────────────────────────

    def get_capabilities_description(self, dataset_ref: dict) -> str:
        """描述该 dataset_ref 支持的分析能力（用于 Agent 决策）。"""
        parsed = self.parse_dataset_ref(dataset_ref)
        if not parsed["has_data"]:
            return ""

        lines = [
            f"**数据仓库**: {parsed['repository']}",
            f"**数据类型**: {parsed['computable_type']}",
            f"**条目数**: {len(parsed['accessions'])}",
            f"**可分析能力**: {', '.join(parsed['analysis_capabilities'][:4])}",
        ]
        return "\n".join(lines)


# ── 便捷函数（供 prompt.py 调用） ─────────────────────────────

def extract_dataset_refs_from_graph(graph: Any) -> list[dict[str, Any]]:
    """从 KnowledgeGraph 中提取所有有效的 dataset_ref。

    Args:
        graph: KnowledgeGraph 实例

    Returns:
        有效的 dataset_ref 列表，附带来源节点信息
    """
    refs = []
    for node_id, node in graph.nodes.items():
        if hasattr(node, 'dataset_ref') and node.dataset_ref.is_valid():
            refs.append({
                "source_node": node_id,
                "dimension": node.dimension.value,
                "node_text": node.text[:100],
                "dataset_ref": {
                    "has_public_data": node.dataset_ref.has_public_data,
                    "repository": node.dataset_ref.repository,
                    "accession_id": node.dataset_ref.accession_id,
                    "url_hint": node.dataset_ref.url_hint,
                    "computable_type": node.dataset_ref.computable_type,
                },
            })
    return refs


def build_quantitative_context(graph: Any, fetch_online: bool = False) -> str:
    """为 LLM prompt 生成定量数据上下文。

    Args:
        graph: KnowledgeGraph 实例
        fetch_online: 是否在线获取数据（会增加延迟）

    Returns:
        可直接注入 prompt 的上下文字符串
    """
    refs = extract_dataset_refs_from_graph(graph)
    if not refs:
        return ""

    tool = QuantitativeDataTool()
    lines = [
        "## 可用定量数据源",
        "",
        "以下节点关联了公开数据集，可用于设计定量分析问题：",
        "",
    ]

    for ref_info in refs[:5]:  # 限制数量
        ds_ref = ref_info["dataset_ref"]
        parsed = tool.parse_dataset_ref(ds_ref)

        lines.append(f"### {ref_info['source_node']} ({ref_info['dimension']})")
        lines.append(f"- **节点内容**: {ref_info['node_text']}...")
        lines.append(f"- **数据仓库**: {parsed['repository']} ({parsed['computable_type']})")
        lines.append(f"- **Accessions**: {', '.join(parsed['accessions'][:5])}")
        lines.append(f"- **可分析**: {', '.join(parsed['analysis_capabilities'][:3])}")

        # 在线获取详细数据（可选）
        if fetch_online:
            result = tool.analyze(ds_ref, max_entries=3)
            if result.success:
                lines.append(f"- **实际数据预览**:")
                lines.append(f"  {result.to_prompt_context()}")

        lines.append("")

    lines.append("**提示**: 针对上述数据源，可设计需要计算/代码验证的定量问题，")
    lines.append("如分辨率比较、构象RMSD、配体结合能等。")

    return "\n".join(lines)
