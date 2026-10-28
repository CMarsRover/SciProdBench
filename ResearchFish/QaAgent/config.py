"""
config.py – 配置管理
====================
统一管理 QaAgent 的运行配置，与上游 ResearchFish config/*.yaml 兼容。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
import os


@dataclass
class LLMConfig:
    model_name: str = "gpt-4"
    api_key: str = ""
    api_base_url: str | None = None
    temperature: float = 0.15
    max_tokens: int = 16384

    @classmethod
    def from_yaml(cls, path: Path) -> LLMConfig:
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls(
            model_name=data.get("model_name", "gpt-4"),
            api_key=os.getenv("QA_API_KEY", "") or os.path.expandvars(str(data.get("api_key", ""))),
            api_base_url=os.getenv("QA_API_BASE_URL") or os.path.expandvars(str(data.get("api_base_url") or "https://api.openai.com/v1")),
            temperature=float(data.get("temperature", 0.15)),
            max_tokens=int(data.get("max_tokens", 16384)),
        )


@dataclass
class RubricConfig:
    """评分体系配置"""
    pass_threshold: float = 0.6
    weights: dict[str, float] = field(default_factory=lambda: {
        "structure_alignment":        1.0,
        "evidence_alignment":         1.2,
        "mechanism_alignment":        1.0,
        "boundary_alignment":         0.8,
        "counterfactual_robustness":  1.0,
        "citation_alignment":         0.9,
    })
    max_dynamic_items: int = 10


@dataclass
class AgentConfig:
    """Agent 整体运行配置。

    多智能体架构:
      - llm:           主 Agent (orchestrator) 使用的模型
      - generator_llm: Question Generation sub-agent 使用的模型
      - rewriter_llm:  Rewrite sub-agent 使用的模型

    未指定 generator_llm / rewriter_llm 时回退到 llm。
    """
    llm: LLMConfig = field(default_factory=LLMConfig)
    generator_llm: LLMConfig | None = None
    rewriter_llm: LLMConfig | None = None
    rubric: RubricConfig = field(default_factory=RubricConfig)
    max_iterations: int = 5
    max_context_tokens: int = 8000
    subgraph_max_depth: int = 3
    subgraph_max_nodes: int = 12
    memory_dir: str = ".qa_memory"
    error_log_dir: str = "errorlogs"
    skill_dir: str = "skills"
    seed: int = 42

    @property
    def effective_generator_llm(self) -> LLMConfig:
        return self.generator_llm or self.llm

    @property
    def effective_rewriter_llm(self) -> LLMConfig:
        return self.rewriter_llm or self.llm

    @classmethod
    def from_yaml(cls, path: Path) -> AgentConfig:
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        llm_cfg = LLMConfig(
            model_name=data.get("model_name", "gpt-4"),
            api_key=os.getenv("QA_API_KEY", "") or os.path.expandvars(str(data.get("api_key", ""))),
            api_base_url=os.getenv("QA_API_BASE_URL") or os.path.expandvars(str(data.get("api_base_url") or "https://api.openai.com/v1")),
            temperature=float(data.get("temperature", 0.15)),
            max_tokens=int(data.get("max_tokens", 16384)),
        )
        rubric_data = data.get("rubric", {})
        rubric_cfg = RubricConfig(
            pass_threshold=float(rubric_data.get("pass_threshold", 0.6)),
            weights=rubric_data.get("weights", RubricConfig().weights),
            max_dynamic_items=int(rubric_data.get("max_dynamic_items", 10)),
        )
        return cls(
            llm=llm_cfg,
            rubric=rubric_cfg,
            max_iterations=int(data.get("max_iterations", 5)),
            max_context_tokens=int(data.get("max_context_tokens", 8000)),
            subgraph_max_depth=int(data.get("subgraph_max_depth", 3)),
            subgraph_max_nodes=int(data.get("subgraph_max_nodes", 12)),
            memory_dir=data.get("memory_dir", ".qa_memory"),
            error_log_dir=data.get("error_log_dir", "errorlogs"),
            skill_dir=data.get("skill_dir", "skills"),
            seed=int(data.get("seed", 42)),
        )

    @classmethod
    def from_multi_yaml(
        cls,
        orchestrator_path: Path,
        generator_path: Path | None = None,
        rewriter_path: Path | None = None,
        **overrides: Any,
    ) -> AgentConfig:
        """从多个 YAML 文件构建多智能体配置。"""
        config = cls.from_yaml(orchestrator_path)
        if generator_path:
            config.generator_llm = LLMConfig.from_yaml(Path(generator_path))
        if rewriter_path:
            config.rewriter_llm = LLMConfig.from_yaml(Path(rewriter_path))
        for k, v in overrides.items():
            if hasattr(config, k):
                setattr(config, k, v)
        return config


def load_prompt_yaml(path: Path) -> str:
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("content", "")
