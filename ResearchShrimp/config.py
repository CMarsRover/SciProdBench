"""
ResearchShrimp — unified configuration module.

§10 of plan.md: AGENT_CONFIG, TOKEN_BUDGET, path helpers, and KSQ_CONFIG.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# LLM API configuration (OpenAI-compatible third-party endpoint)
# ---------------------------------------------------------------------------

LLM_API_BASE_URL: str = os.environ.get(
    "RESEARCH_LLM_API_URL", "http://35.220.164.252:3888/v1/")
# API key is read from this env var at call time.
# You can also set LLM_API_KEY_FALLBACK directly here for local dev.
LLM_API_KEY_ENV: str = "RESEARCH_LLM_API_KEY"
# ← 把你的 key 填在这里
LLM_API_KEY_FALLBACK: str = "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH"

# ---------------------------------------------------------------------------
# Web search (SerpApi) configuration
# ---------------------------------------------------------------------------

# ← 把你的 SerpApi key 填在这里
SERPAPI_KEY: str = "e8677163085fc630adf1ac3851f60601b31c17cdccd4b10acb971258abfe2f9e"

# ---------------------------------------------------------------------------
# §10  Agent configuration
# ---------------------------------------------------------------------------

AGENT_CONFIG = {
    "planning_agent": {
        "provider": "google",
        "model": "gemini-3-flash-preview",
        "temperature": 0.3,
        "max_tokens": 6000,
        "stateless": True,
    },
    "search_agent": {
        "provider": "google",
        "model": "gemini-3-flash-preview",
        "temperature": 0.5,
        "max_tokens": 6000,
        # Max LLM turns per attempt (last turn is synthesis-only)
        "max_llm_calls": 5,
        # Max web (L3) searches per attempt; local (L2) searches are unlimited
        "max_web_searches_per_attempt": 2,
    },
    "read_agent": {
        "provider": "google",
        "model": "gemini-3-flash-preview",
        "temperature": 0.3,
        "max_tokens": 6000,
    },
    "supervisor": {
        "provider": "anthropic",
        "model": "claude-haiku-4-5-20251001",
        "temperature": 0.3,
        "max_tokens": 32000,
    },
    "ksq_validator": {
        "provider": "anthropic",
        "model": "claude-haiku-4-5-20251001",
        "temperature": 0.1,
    },
    "synthesis_agent": {
        "provider": "anthropic",
        "model": "claude-haiku-4-5-20251001",
        "temperature": 0.4,
        "max_tokens": 32000,
    },
}

TOKEN_BUDGET = {
    # Router
    "router_l0_per_paper": 200,
    "router_l0_top_k": 5,
    "router_l1_per_section": 500,
    "router_l2_per_eu": 300,
    # Harness
    "harness_l0_max_tokens": 80,
    "harness_l1_max_tokens": 150,
    "harness_l2_max_tokens": 250,
    # KSQ summary
    "ksq_summary_max_tokens": 300,
    "signal_done_reasoning_max_tokens": 300,
    # Compaction threshold
    "explorer_context_compact_threshold": 12000,
}

# ---------------------------------------------------------------------------
# Filesystem root
# ---------------------------------------------------------------------------

RESEARCH_DIR: Path = Path(".research")

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------


def ksq_dir(query_id: str) -> Path:
    """Return the directory that holds all KSQ JSON files for *query_id*."""
    return RESEARCH_DIR / "ksqs" / query_id


def events_path(query_id: str) -> Path:
    """Return the append-only JSONL event log path for *query_id*."""
    return ksq_dir(query_id) / "events.jsonl"


def trajectories_dir(query_id: str) -> Path:
    """Return the trajectories output directory for *query_id*."""
    return RESEARCH_DIR / "trajectories" / query_id


def library_dir() -> Path:
    """Return the local paper library directory (search index + paper store)."""
    return RESEARCH_DIR / "library"


def memory_dir() -> Path:
    """Return the shared cross-query memory directory (ksq_answers, search_patterns)."""
    return RESEARCH_DIR / "memory"


# ---------------------------------------------------------------------------
# KSQ behaviour config
# ---------------------------------------------------------------------------

KSQ_CONFIG: dict = {
    "max_attempts": 4,
    "max_ksq_multiplier": 2.0,
}

# ---------------------------------------------------------------------------
# Search cache (library-first, two-layer)
# ---------------------------------------------------------------------------

SEARCH_CACHE: dict = {
    # Min BM25 hits required to serve from local library (Layer 2 gate).
    # Set to 1: if even one paper scores strongly enough, serve from library.
    "local_min_hits": 1,
    # Min BM25 score to count as a relevant hit (filters noise).
    # BM25Okapi raw scores on an 18-doc corpus typically range 5–43.
    # Scores <15 are partial/noise matches; ≥15 indicate the target paper is
    # actually present in the library.  Below this threshold the call falls
    # through to websearch (Layer 3).
    "local_min_score": 15.0,
}

# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------

FILE_ENCODING: str = "utf-8"
