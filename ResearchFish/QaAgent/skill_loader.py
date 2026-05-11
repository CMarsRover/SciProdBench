"""
skill_loader.py – 技能加载与注册
==================================
从 skills/ 目录解析 Markdown 格式的 skill 文件（YAML frontmatter + 正文），
按领域关键词匹配知识图谱内容，实现渐进式的 skill 披露。

披露层级:
  Level 0 (dormant)   : skill 存在但不暴露给 LLM
  Level 1 (awareness) : system prompt 中简短提及可用 skill
  Level 2 (activation): 检测到领域匹配，注入 skill 核心协议
  Level 3 (deep guide): 将 skill 的详细步骤融入生成/改写提示
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Any

import yaml


class DisclosureLevel(IntEnum):
    DORMANT = 0
    AWARENESS = 1
    ACTIVATION = 2
    DEEP_GUIDE = 3


@dataclass
class Skill:
    """解析后的 skill 数据结构。"""
    name: str
    description: str
    body: str
    source_path: Path
    domain_keywords: list[str] = field(default_factory=list)
    trigger_dimensions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_markdown(cls, path: Path) -> Skill:
        """从 Markdown 文件解析 skill（YAML frontmatter + body）。"""
        text = path.read_text(encoding="utf-8")
        name, description, meta, body = _parse_frontmatter(text)

        keywords = meta.pop("domain_keywords", None) or _infer_domain_keywords(name, description, body)
        trigger_dims = meta.pop("trigger_dimensions", None) or []

        return cls(
            name=name,
            description=description,
            body=body,
            source_path=path,
            domain_keywords=keywords,
            trigger_dimensions=trigger_dims,
            metadata=meta,
        )

    def get_awareness_summary(self) -> str:
        first_line = self.body.strip().split("\n")[0] if self.body.strip() else self.description
        return f"[{self.name}] {first_line}"

    def get_activation_prompt(self) -> str:
        """提取核心协议部分（## 核心流程 / Protocol 到下一个 ## 之前）。"""
        sections = _extract_sections(self.body)
        for title, content in sections:
            if any(kw in title for kw in ("核心流程", "Protocol", "protocol", "流程")):
                return content.strip()
        return self.body[:1500]

    def get_full_prompt(self) -> str:
        return self.body


class SkillRegistry:
    """管理所有可用的 skill，支持按领域自动匹配。"""

    def __init__(self):
        self._skills: dict[str, Skill] = {}

    @property
    def skills(self) -> dict[str, Skill]:
        return dict(self._skills)

    def register(self, skill: Skill) -> None:
        self._skills[skill.name] = skill

    def load_directory(self, skill_dir: Path) -> int:
        """加载目录下所有 .md skill 文件，返回加载数量。"""
        loaded = 0
        if not skill_dir.exists():
            return loaded
        for md_file in sorted(skill_dir.glob("skill_*.md")):
            try:
                skill = Skill.from_markdown(md_file)
                self.register(skill)
                loaded += 1
            except Exception:
                continue
        return loaded

    def match_skills(
        self,
        node_texts: list[str],
        dimensions: set[str] | None = None,
        paper_id: str = "",
    ) -> list[tuple[Skill, DisclosureLevel]]:
        """根据图谱内容匹配 skill 并确定披露层级。

        匹配逻辑:
          - 关键词命中 >= 3 个不同节点文本 → ACTIVATION 或更高
          - 关键词命中 >= 5 且维度匹配 → DEEP_GUIDE
          - 关键词命中 1-2 → AWARENESS
          - 无命中 → 不返回
        """
        results: list[tuple[Skill, DisclosureLevel]] = []

        combined_text = " ".join(node_texts).lower()
        dims = dimensions or set()

        for skill in self._skills.values():
            hit_count = _count_keyword_hits(skill.domain_keywords, combined_text)

            dim_match = bool(
                skill.trigger_dimensions
                and dims & set(skill.trigger_dimensions)
            )

            if hit_count == 0:
                continue

            if hit_count >= 10 or (hit_count >= 5 and dim_match):
                level = DisclosureLevel.DEEP_GUIDE
            elif hit_count >= 3:
                level = DisclosureLevel.ACTIVATION
            else:
                level = DisclosureLevel.AWARENESS

            results.append((skill, level))

        results.sort(key=lambda x: x[1], reverse=True)
        return results


# ── 内部工具函数 ──────────────────────────────────────────────

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_frontmatter(text: str) -> tuple[str, str, dict[str, Any], str]:
    """解析 YAML frontmatter，返回 (name, description, metadata, body)。"""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return ("unknown", "", {}, text)

    yaml_str = match.group(1)
    body = text[match.end():]

    try:
        meta = yaml.safe_load(yaml_str) or {}
    except yaml.YAMLError:
        meta = {}

    name = meta.pop("name", "unknown")
    description = meta.pop("description", "")
    return (name, description, meta, body)


_CHEM_KEYWORDS = [
    # 中文核心
    "化学", "反应", "聚合", "催化", "分子", "热力学", "动力学",
    "共聚", "位阻", "取代基", "自由能", "活性", "速率常数",
    "高分子", "共轭", "机理", "实验",
    # 英文 — 使用词干前缀（≥4字符可触发词干匹配）
    "chemistry", "chemic",       # chemical, chemically
    "reaction", "react",         # reactive, reactivity, reacting
    "polymer", "polymeriz",      # polymerization, polymerize
    "catalyt", "catalys",        # catalytic, catalyst, catalysis
    "molecul",                   # molecule, molecular
    "thermodynamic",
    "kinetic", "kinase",
    "copolymer",
    "steric",
    "substituent",
    "free energy", "ΔG", "δg",
    "reactiv",                   # reactive, reactivity
    "rate constant",
    "macromolecul",
    "conjugat",                  # conjugate, conjugation, conjugated
    "mechanism",
    "experiment",
    # 酶化学 / 物理化学 / 化学动力学 扩展
    "activation energy", "activation energ",
    "arrhenius",
    "pka", "pk_a",
    "deproton",                  # deprotonation, deprotonated
    "protonation",
    "electrostatic",
    "salt-bridge", "salt bridge",
    "h-bond", "hydrogen bond",
    "active site",
    "transition state",
    "quantum tunnel",
    "enzyme", "enzymat",         # enzymatic
    "residue",
    "kcal", "kj/mol",
    "equilibrium", "equilibri",
    "endotherm", "exotherm",
    "enthalpy", "entropy",
    "gibbs",
    "conformati",                # conformation, conformational
    "isomer",
    "oxidat", "reduct",         # oxidation, reduction
    "acid", "base",
    "ligand",
    "substrate",
    "inhibit",                   # inhibitor, inhibition
]


def _count_keyword_hits(keywords: list[str], text: str) -> int:
    """统计关键词命中数，对 ≥4 字符的英文关键词自动做词干前缀匹配。"""
    count = 0
    for kw in keywords:
        kw_lower = kw.lower()
        if kw_lower in text:
            count += 1
    return count


def _infer_domain_keywords(name: str, description: str, body: str) -> list[str]:
    """从 skill 内容自动推断领域关键词。"""
    combined = f"{name} {description} {body}".lower()

    if any(kw in combined for kw in ["化学", "chemistry", "chem"]):
        return _CHEM_KEYWORDS

    words = re.findall(r"[\u4e00-\u9fff]+|[a-zA-Z]{4,}", combined)
    from collections import Counter
    freq = Counter(words)
    stopwords = {"this", "that", "with", "from", "have", "will", "should", "when", "which"}
    return [w for w, _ in freq.most_common(20) if w not in stopwords]


def _extract_sections(body: str) -> list[tuple[str, str]]:
    """从 Markdown body 中提取 ## 级别的段落。"""
    sections: list[tuple[str, str]] = []
    current_title = ""
    current_lines: list[str] = []

    for line in body.split("\n"):
        if line.startswith("## "):
            if current_title or current_lines:
                sections.append((current_title, "\n".join(current_lines)))
            current_title = line.lstrip("# ").strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_title or current_lines:
        sections.append((current_title, "\n".join(current_lines)))

    return sections
