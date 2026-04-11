"""
ContextBuilder: converts a seed from judged_results into structured search-round context.

Core responsibilities:
  - Traverse all subtasks under a seed; each subtask = one SearchRound
  - Assign cite_key = ref_id for ref_judgments (e.g. "ref_27")
  - Assign cite_key = "extra_N" for extra_hits (globally incrementing)
  - Extract eu_dimensions (dimension prefixes) from eu_alignment
  - Build a global cite_key → ArticleEntry mapping
  - Detect L1/L2 hierarchy and attach L2 drilldown rounds to their parent L1
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class ArticleEntry:
    """Single article entry, unifying the view of ref_judgment and extra_hit."""
    cite_key: str           # "ref_27" or "extra_1" (short format)
    title: str
    abstract: str           # may be empty; falls back to citation_context or snippet
    citation_type: str      # "supportive" / "contrastive" / "derivative" / "unknown"
    # citation context (ref_judgment only; empty for extra_hit)
    citation_context: str
    source: str             # "ref_judgment" or "extra_hit"
    # for citations_used output
    ref_id: Optional[str]   # ref_judgment's ref_id
    url: Optional[str]      # extra_hit's URL
    doi: Optional[str]      # ref_judgment's DOI


@dataclass
class SearchRound:
    """One subtask corresponds to one search round."""
    round_index: int          # globally incrementing, shared by L1 and L2
    subtask_id: str
    description: str          # subtask description, used as search direction hint
    eu_dimensions: list[str]  # dimension prefixes extracted from eu_alignment
    articles: list[ArticleEntry] = field(default_factory=list)
    # --- new fields for Tree-of-Thought hierarchy ---
    level: int = 1                              # 1 = L1, 2 = L2
    # L2's parent subtask_id; None for L1
    parent_id: Optional[str] = None
    # from subtask.queries[0].query_text; falls back to description
    query_text: str = ""
    # whether this L1 has L2 child searches
    has_drilldown: bool = False
    drilldown_rounds: list["SearchRound"] = field(
        default_factory=list)  # L2 children
    # display index for L1 (Round 1, Round 2 ...)
    l1_index: int = 0
    # display index for L2 within parent (1.1, 1.2 ...)
    l2_index: int = 0


# ---------------------------------------------------------------------------
# ContextBuilder
# ---------------------------------------------------------------------------

class ContextBuilder:
    """Converts seed data into structured search-round context.

    Usage::

        builder = ContextBuilder(max_articles_per_round=8)
        search_rounds, cite_map = builder.build(seed)
        # search_rounds: L1-only list; each L1's drilldown_rounds contains its L2 children
    """

    def __init__(
        self,
        max_articles_per_round: int = 8,
        max_abstract_chars: int = 400,
        max_context_chars: int = 200,
    ) -> None:
        self.max_articles_per_round = max_articles_per_round
        self.max_abstract_chars = max_abstract_chars
        self.max_context_chars = max_context_chars

    def build(
        self,
        seed: dict,
    ) -> tuple[list[SearchRound], dict[str, ArticleEntry]]:
        """Build search-round context.

        Args:
            seed: a seed entry from judged_results

        Returns:
            - search_rounds: L1-only SearchRound list; each L1's drilldown_rounds
                             contains its L2 children (empty subtasks are skipped)
            - cite_map: global cite_key → ArticleEntry mapping
        """
        subtasks = seed.get("subtasks", [])
        cite_map: dict[str, ArticleEntry] = {}
        extra_counter = 0  # global incrementing extra_hit counter

        # --- Pass 1: build all SearchRounds (both L1 and L2) ---
        all_rounds: dict[str, SearchRound] = {}   # subtask_id → SearchRound
        l1_rounds: list[SearchRound] = []          # ordered L1 list
        # L2 list (to be attached later)
        l2_rounds: list[SearchRound] = []

        l1_display_index = 0  # L1 display counter

        for subtask in subtasks:
            subtask_id = subtask.get("subtask_id", "")
            description = subtask.get("description", "")
            eu_alignment = subtask.get("eu_alignment", [])
            ref_judgments = subtask.get("ref_judgments", [])
            extra_hits = subtask.get("extra_hits", [])

            # Determine level and parent_id
            level = subtask.get("level", 1)
            parent_id = subtask.get("parent_id", None)

            # Infer level from subtask_id if not explicitly provided
            if level == 1 and parent_id is None:
                # Check subtask_id pattern: seed_XXX_L2_YY → L2
                if "_L2_" in subtask_id:
                    level = 2
                    # Try to infer parent_id from subtask_id pattern
                    # e.g. "seed_001_L2_00" → parent could be "seed_001_L1_00"
                    # but we rely on explicit parent_id field; leave as None if absent

            # Extract eu_dimensions
            eu_dimensions = self._extract_eu_dimensions(eu_alignment)

            # Extract query_text from queries field
            query_text = self._extract_query_text(subtask, description)

            # Build article list
            articles: list[ArticleEntry] = []

            # Process ref_judgments
            for ref_j in ref_judgments:
                entry = self._build_ref_entry(ref_j)
                if entry is not None:
                    articles.append(entry)
                    cite_map[entry.cite_key] = entry

            # Process extra_hits
            for extra_h in extra_hits:
                extra_counter += 1
                entry = self._build_extra_entry(extra_h, extra_counter)
                articles.append(entry)
                cite_map[entry.cite_key] = entry

            # Skip subtasks with no articles
            if not articles:
                logger.debug(
                    "subtask %s has no articles, skipping SearchRound", subtask_id
                )
                continue

            # Truncate: at most max_articles_per_round per round
            if len(articles) > self.max_articles_per_round:
                logger.debug(
                    "subtask %s article count %d exceeds limit %d, truncating",
                    subtask_id, len(articles), self.max_articles_per_round,
                )
                articles = articles[: self.max_articles_per_round]

            sr = SearchRound(
                round_index=0,          # filled in below
                subtask_id=subtask_id,
                description=description,
                eu_dimensions=eu_dimensions,
                articles=articles,
                level=level,
                parent_id=parent_id,
                query_text=query_text,
                has_drilldown=False,    # filled in pass 2
                drilldown_rounds=[],    # filled in pass 2
                l1_index=0,             # filled in below
                l2_index=0,             # filled in pass 2
            )

            all_rounds[subtask_id] = sr

            if level == 2:
                l2_rounds.append(sr)
            else:
                l1_display_index += 1
                sr.l1_index = l1_display_index
                sr.round_index = l1_display_index
                l1_rounds.append(sr)

        # --- Pass 2: attach L2 rounds to their parent L1 ---
        for l2_sr in l2_rounds:
            parent_id = l2_sr.parent_id
            if parent_id and parent_id in all_rounds:
                parent_sr = all_rounds[parent_id]
                parent_sr.has_drilldown = True
                l2_index = len(parent_sr.drilldown_rounds) + 1
                l2_sr.l2_index = l2_index
                l2_sr.l1_index = parent_sr.l1_index
                l2_sr.round_index = l2_index  # local index within parent
                parent_sr.drilldown_rounds.append(l2_sr)
            else:
                # No parent found: treat as orphan L1
                logger.warning(
                    "L2 subtask %s has no matching parent_id=%s, treating as L1",
                    l2_sr.subtask_id, parent_id,
                )
                l1_display_index += 1
                l2_sr.level = 1
                l2_sr.l1_index = l1_display_index
                l2_sr.round_index = l1_display_index
                l1_rounds.append(l2_sr)

        return l1_rounds, cite_map

    # ------------------------------------------------------------------
    # Internal methods
    # ------------------------------------------------------------------

    def _extract_eu_dimensions(self, eu_alignment: list[str]) -> list[str]:
        """Extract dimension prefixes from eu_alignment (deduplicated).

        Example: ["claim_1", "mechanism_1", "claim_2"] → ["claim", "mechanism"]
        """
        dims: list[str] = []
        seen: set[str] = set()
        for eu_id in eu_alignment:
            parts = eu_id.split("_")
            if parts:
                dim = parts[0]
                if dim not in seen:
                    dims.append(dim)
                    seen.add(dim)
        return dims

    def _extract_query_text(self, subtask: dict, fallback: str) -> str:
        """Extract query_text from subtask.queries[0].query_text.

        Priority: subtask.queries[0].query_text > subtask.description > subtask_id
        """
        queries = subtask.get("queries", [])
        if queries:
            qt = queries[0].get("query_text", "") or ""
            if qt:
                return qt
        return fallback or subtask.get("subtask_id", "")

    def _build_ref_entry(self, ref_j: dict) -> Optional[ArticleEntry]:
        """Build ArticleEntry from ref_judgment.

        Abstract fallback rule:
          Use abstract first; fall back to citation_context if empty;
          keep entry even if both are empty (title serves as weak evidence).
        """
        ref_id = ref_j.get("ref_id", "")
        if not ref_id:
            logger.warning("ref_judgment missing ref_id, skipping: %s", ref_j)
            return None

        title = ref_j.get("title", "")
        raw_abstract = ref_j.get("abstract") or ""
        citation_context = ref_j.get("citation_context") or ""
        citation_type = ref_j.get("citation_type", "unknown")
        doi = ref_j.get("doi") or ref_j.get("ref_id")

        # abstract fallback
        if raw_abstract:
            abstract = raw_abstract[: self.max_abstract_chars]
        elif citation_context:
            abstract = citation_context[: self.max_abstract_chars]
            logger.debug(
                "ref %s abstract empty, falling back to citation_context", ref_id)
        else:
            abstract = ""
            logger.debug(
                "ref %s abstract and citation_context both empty, keeping title only", ref_id)

        # citation_context truncation
        ctx = citation_context[: self.max_context_chars] if citation_context else ""

        return ArticleEntry(
            cite_key=ref_id,
            title=title,
            abstract=abstract,
            citation_type=citation_type,
            citation_context=ctx,
            source="ref_judgment",
            ref_id=ref_id,
            url=None,
            doi=doi if doi != ref_id else None,
        )

    def _build_extra_entry(self, extra_h: dict, counter: int) -> ArticleEntry:
        """Build ArticleEntry from extra_hit.

        Abstract fallback rule:
          Use abstract first; fall back to snippet if empty;
          keep entry even if both are empty (title serves as weak evidence).
        """
        cite_key = f"extra_{counter}"
        title = extra_h.get("title", "")
        raw_abstract = extra_h.get("abstract") or ""
        snippet = extra_h.get("snippet") or ""
        url = extra_h.get("url") or ""

        # abstract fallback
        if raw_abstract:
            abstract = raw_abstract[: self.max_abstract_chars]
        elif snippet:
            abstract = snippet[: self.max_abstract_chars]
            logger.debug(
                "extra_hit %s abstract empty, falling back to snippet", cite_key)
        else:
            abstract = ""
            logger.debug(
                "extra_hit %s abstract and snippet both empty, keeping title only", cite_key)

        return ArticleEntry(
            cite_key=cite_key,
            title=title,
            abstract=abstract,
            citation_type="unknown",
            citation_context="",
            source="extra_hit",
            ref_id=None,
            url=url or None,
            doi=None,
        )
