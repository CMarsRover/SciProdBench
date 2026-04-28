"""
Rubric Scorer: Score an EU-DAG against the 6-dimension structural rubric.
Mix of structural (graph query) and semantic (simple heuristic) checks.

This scorer also enforces the two RED LINES from the synthesizer system
prompt (see synthesizer.py §0.2):
  RL1 — UNRECOGNIZED ENTITY: question references named entities that no
                             provided source covers
  RL2 — TIME-VARYING CONSENSUS: present-tense consensus claims must have
                                inline year + year-ceiling disclosure

Both checks operate on the raw answer text and source list, since the
EU-DAG abstracts away the surface forms (year strings, proper nouns)
needed to detect these failures.
"""

import re
from datetime import datetime
from typing import Optional

from models import EpistemicGraph, RubricScores


# ─── Red-line detection helpers ────────────────────────────────────

# Multi-word capitalized phrases (e.g. "MAGI-1 Scaffold", "Visual Cortex")
_PROPER_PHRASE_RE = re.compile(r"\b[A-Z][a-zA-Z]*(?:[-\s][A-Z][a-zA-Z0-9]*)+\b")

# All-caps acronyms ≥2 chars, optional trailing digits (BERT, GPT-4, fMRI is mixed → handled below)
_ACRONYM_RE = re.compile(r"\b[A-Z]{2,}\d*\b")

# Mixed-case technical names with digits (GPT-3, BERT-base, MAGI-1, alpha7)
_NAMED_SYSTEM_RE = re.compile(r"\b[A-Z][a-zA-Z]{1,}-?\d+[a-zA-Z]?\b")

# Common English caps that are NOT scientific entities — never flag these
_PROPER_NOUN_STOPLIST = {
    "I", "A", "AN", "THE", "AS", "OF", "AND", "OR", "TO", "IS", "IN", "ON",
    "FOR", "BY", "AT", "WITH", "FROM", "USA", "UK", "EU", "WHO", "WHAT",
    "WHEN", "WHERE", "WHY", "HOW", "DR", "MR", "MRS", "MS", "PHD",
    # Common technical "weak signals" — too generic to count as entities
    "AI", "ML", "DL", "NLP", "CV", "RL", "DNA", "RNA", "PDF", "API",
    "URL", "CPU", "GPU", "RAM", "OS", "IT",
}

# Trigger phrases that indicate a "current consensus / state-of-the-art" claim
_TIME_VARYING_TRIGGERS = (
    r"current(?:ly)?\s+(?:understood|believed|thought|view|consensus|"
    r"state[-\s]of[-\s]the[-\s]art|known)",
    r"recent(?:ly)?\s+(?:findings?|work|studies|research|advances?|results?)",
    r"now\s+(?:believed|thought|understood|known)",
    r"state[-\s]of[-\s]the[-\s]art",
    r"\bSOTA\b",
    r"the\s+field[''']s?\s+view",
    r"as\s+of\s+today",
    r"latest\s+(?:findings?|research|consensus|results?)",
    r"present[-\s]day\s+(?:understanding|view|consensus)",
)
_TIME_VARYING_RE = re.compile("|".join(_TIME_VARYING_TRIGGERS), re.IGNORECASE)
_INLINE_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_YEAR_CEILING_DISCLOSURE_RE = re.compile(
    r"(?:year[-\s]ceiling|most\s+recent\s+(?:evidence|source|study)|"
    r"newest\s+(?:source|paper|reference)|"
    r"no\s+sources?\s+(?:after|past|beyond)|"
    r"post[-\s]\d{4}\s+developments?|"
    r"may\s+not\s+be\s+reflected|"
    r"later\s+developments?\s+may)",
    re.IGNORECASE,
)
_UNRECOGNIZED_SECTION_RE = re.compile(
    r"(?im)^\s*#+\s*.*(?:unrecognized|unsupported|missing)[-\s\w]*entit",
)

# Stale = older than this many years (matches synthesizer prompt §0.2 RL2)
_STALE_THRESHOLD_YEARS = 5


def _extract_named_entities(text: str) -> set[str]:
    """Extract candidate scientific named entities from a piece of text.

    Conservative: returns proper-noun phrases, acronyms (≥2 chars), and
    named-system patterns (Word-Digit). Filters out common English caps
    via _PROPER_NOUN_STOPLIST.
    """
    candidates: set[str] = set()
    for m in _PROPER_PHRASE_RE.finditer(text):
        candidates.add(m.group())
    for m in _ACRONYM_RE.finditer(text):
        tok = m.group()
        if tok.upper() not in _PROPER_NOUN_STOPLIST:
            candidates.add(tok)
    for m in _NAMED_SYSTEM_RE.finditer(text):
        candidates.add(m.group())
    return candidates


def _entity_in_corpus(entity: str, corpus_texts: list[str]) -> bool:
    """Case-insensitive substring match across any corpus text."""
    needle = entity.lower()
    for t in corpus_texts:
        if needle in t.lower():
            return True
    return False


class RubricScorer:
    """
    6 维 rubric scorecard:
      Dim 1: Explicit Criteria Coverage (0.18)
      Dim 2: Implicit Criteria & Depth (0.18)
      Dim 3: Synthesis Quality (0.18)
      Dim 4: Citation & Evidence Grounding (0.14)
      Dim 5: Communication Quality (0.08)
      Dim 6: Instruction Following (0.12)
      Dim 7: Red Lines (0.12)            ← NEW

    Dim 7 enforces the two non-negotiable red lines defined in the
    synthesizer system prompt §0.2 (unrecognized entity, time-varying
    consensus). Violations are heavy: a single RL1 violation alone caps
    the dim score at 0.0 → -12% to overall.
    """

    DIM_WEIGHTS = {
        "explicit":              0.18,
        "implicit":              0.18,
        "synthesis":             0.18,
        "citations":             0.14,
        "communication":         0.08,
        "instruction_following": 0.12,
        "red_lines":             0.12,    # NEW
    }

    REMEDY_HINTS = {
        # ── existing ──────────────────────────────────────────────
        "E2_no_verdict": "Add a Verdict section that directly answers the root question with an explicit stance",
        "E3_verdict_stance": "The verdict must take a position (yes/no/partially), not just enumerate",
        "S1_no_synthesis": "Add a Cross-Cutting Synthesis section connecting ≥2 evidence bodies",
        "S2_unresolved_tensions": "When claims contradict, add a resolution node explaining the discrepancy",
        "C1_ungrounded": "Add citations to all Claim and Mechanism nodes; if no source exists, state it explicitly",
        "C3_low_quality_source": "Replace YouTube/blog citations with peer-reviewed sources for mechanism claims",
        "C4_inconsistent_format": "Standardize all citations to [N] format",
        "F2_premature_abstention": "Instead of 'no evidence found', try alternative search terms or state the limitation explicitly",
        "I4_no_alternatives": "Name at least one competing explanation for the core mechanism",
        # ── NEW: red-line remedies ────────────────────────────────
        "R1_unsupported_entity":
            "RED LINE 1 violated: the question mentions named entities that no source covers. "
            "Either (a) add an explicit '## Unrecognized-Entity Check' subsection in Premise Audit "
            "naming the unsupported entities and refusing mechanistic claims about them, or "
            "(b) trigger a re-retrieval with a more specific query for those entities.",
        "R1_check_section_missing":
            "Add a 'Unrecognized-Entity Check' subsection inside Premise Audit. "
            "Either list any question entities NOT covered by sources, or write "
            "'All named entities in the question are covered by at least one source.'",
        "R2_year_inline_missing":
            "RED LINE 2 violated: at least one 'current/recent/state-of-the-art' claim "
            "lacks an inline 4-digit year within the same sentence/clause. "
            "Rewrite each such claim to include the supporting source's year inline, e.g. "
            "'a 2023 meta-analysis [4] concluded...'",
        "R2_year_ceiling_missing":
            "Newest cited source is more than 5 years old, but the answer makes "
            "present-tense consensus claims without disclosing the year-ceiling. "
            "Add a sentence in Limitations & Boundaries: 'Most recent evidence "
            "available is from YEAR; post-YEAR developments may not be reflected.'",
        "R2_stale_consensus_claim":
            "RED LINE 2 violated: a 'current consensus' claim is supported only by "
            "sources older than 5 years and no year-ceiling qualifier is present. "
            "Either downgrade the wording (e.g. 'as of YEAR, the dominant view was…') "
            "or trigger re-retrieval for newer sources.",
        # ── NEW: tier-related remedies ────────────────────────────
        "C5_tier_misuse":
            "A mechanism/causal claim cites only Tier-3/4 sources when Tier-2 "
            "(peer-reviewed) sources are present in the retrieval set. "
            "Re-cite the claim from the highest available tier, per §0.4.",
        "C6_internal_ignored":
            "Tier-1 INTERNAL sources are present in the retrieval set but not "
            "cited in core mechanistic claims. Prefer internal sources over "
            "external ones for mechanism unless recency is the point.",
    }

    def score(
        self,
        dag: EpistemicGraph,
        question: str,
        answer: Optional[str] = None,
        sources: Optional[list] = None,
    ) -> RubricScores:
        """Score the EU-DAG plus (optionally) the raw answer + sources.

        ``answer`` and ``sources`` enable text-level red-line checks
        (RL1 unrecognized entity, RL2 time-varying consensus) and
        tier-aware citation checks. They are optional so existing
        callers keep working.
        """
        criterion_scores = {}
        failure_flags = []

        # ─── Dim 1: Explicit Criteria ───────────────────────────
        has_verdict = any(n.node_type == "Verdict" for n in dag.nodes)
        criterion_scores["E2"] = 1.0 if has_verdict else 0.0
        if not has_verdict:
            failure_flags.append("E2_no_verdict")

        subqs = [n for n in dag.nodes if n.node_type == "SubQuestion"]
        if subqs:
            answered = sum(
                1 for sq in subqs
                if any(
                    e.source_id != sq.id and e.target_id == sq.id and e.edge_type == "answers"
                    for e in dag.edges
                ) or any(
                    e.source_id == sq.id and e.edge_type == "answers"
                    for e in dag.edges
                )
            )
            criterion_scores["E4"] = answered / len(subqs)
        else:
            criterion_scores["E4"] = 1.0

        # ─── Dim 2: Implicit Criteria (applicability-conditional) ──
        # The synthesizer prompt §1.2 makes Premise Audit, Limitations,
        # and Alternative Explanations OPTIONAL and trigger-driven. So
        # we only PENALIZE absence when there is evidence the section
        # SHOULD have appeared. Otherwise we credit the answer (1.0).

        has_boundary    = any(n.node_type == "Boundary"     for n in dag.nodes)
        has_contradicts = any(e.edge_type == "contradicts"  for e in dag.edges)
        has_premise     = any(n.node_type == "PremiseCheck" for n in dag.nodes)

        # I1 — Limitations / Boundaries
        # Required only when RL1 or RL2 fires (handled by Dim 7) OR
        # when the answer is "deep" enough that boundary-setting is
        # expected. We approximate "deep" by node count > 15 (mirrors
        # §0.3 depth budget medium+).
        is_deep_answer = len(dag.nodes) > 15
        if is_deep_answer and not has_boundary:
            criterion_scores["I1"] = 0.5
        else:
            criterion_scores["I1"] = 1.0 if (has_boundary or not is_deep_answer) else 0.5

        # I4 — Alternative Explanations
        # Only penalize when the question/answer has substantive
        # mechanism content (≥2 Mechanism nodes), since simple lookups
        # legitimately have no alternatives.
        n_mech = sum(1 for n in dag.nodes if n.node_type == "Mechanism")
        if n_mech >= 2 and not has_contradicts:
            criterion_scores["I4"] = 0.5
            failure_flags.append("I4_no_alternatives")
        else:
            criterion_scores["I4"] = 1.0

        # I_premise — Premise Audit
        # Only required when RL1 fires (handled in Dim 7 via
        # R1_check_section_missing). Here we just credit presence as a
        # bonus: present → 1.0, absent → 0.8 (mild signal, not a
        # failure, since most well-posed questions don't need it).
        criterion_scores["I_premise"] = 1.0 if has_premise else 0.8

        # ─── Dim 3: Synthesis (applicability-conditional) ──────
        # Per synthesizer §1.2 O2: Cross-Cutting Synthesis is only
        # required when ≥2 distinct evidence streams exist. We
        # approximate "≥2 evidence streams" by counting Evidence /
        # Mechanism nodes — if there's only one, demanding synthesis
        # edges is a category error.
        synth_edges = [e for e in dag.edges if e.edge_type == "synthesizes"]
        n_evidence_like = sum(
            1 for n in dag.nodes
            if n.node_type in ("Evidence", "Mechanism")
        )
        if n_evidence_like >= 2:
            criterion_scores["S1"] = min(1.0, len(synth_edges) / 2)
            if len(synth_edges) == 0:
                failure_flags.append("S1_no_synthesis")
        else:
            # Single evidence stream → synthesis legitimately N/A
            criterion_scores["S1"] = 1.0

        # ─── Dim 4: Citations ───────────────────────────────────
        claim_like = [
            n for n in dag.nodes
            if n.node_type in ("Claim", "Mechanism", "Evidence")
        ]
        if claim_like:
            cited = sum(1 for n in claim_like if n.citations)
            criterion_scores["C1"] = cited / len(claim_like)
            if criterion_scores["C1"] < 0.5:
                failure_flags.append("C1_ungrounded")
        else:
            criterion_scores["C1"] = 0.0

        # ─── Dim 5: Communication ───────────────────────────────
        if has_verdict:
            verdict_nodes = [n for n in dag.nodes if n.node_type == "Verdict"]
            verdict_ids = {n.id for n in verdict_nodes}
            early_ids = {n.id for n in dag.nodes[:3]}
            criterion_scores["M1"] = 1.0 if verdict_ids & early_ids else 0.5
        else:
            criterion_scores["M1"] = 0.0

        # ─── Dim 6: Instruction Following ───────────────────────
        # Per §0.3 depth budget + §1.2 (optional sections), a single-
        # fact answer can legitimately have ~3 nodes (Verdict + 1-2
        # Claims + maybe an Evidence). The old 8-node floor punished
        # well-calibrated short answers. New band: 3-30 is acceptable,
        # with sub-3 mildly penalized and >30 progressively penalized.
        node_count = len(dag.nodes)
        if 3 <= node_count <= 30:
            criterion_scores["F1"] = 1.0
        elif node_count < 3:
            criterion_scores["F1"] = 0.5
        else:
            criterion_scores["F1"] = max(0.0, 1.0 - (node_count - 30) / 20)

        # ─── Dim 7: Red Lines (text-level) ──────────────────────
        # Only runs if answer text was provided. Without the raw answer
        # we cannot detect surface-form patterns (years, proper nouns).
        red_line_diagnostics: dict = {}
        if answer is not None:
            rl_scores, rl_flags, red_line_diagnostics = self._check_red_lines(
                answer=answer,
                question=question,
                sources=sources or [],
            )
            criterion_scores.update(rl_scores)
            failure_flags.extend(rl_flags)

            # Tier-aware citation checks (best-effort; only with sources)
            if sources:
                tier_scores, tier_flags = self._check_tier_usage(
                    answer=answer,
                    sources=sources,
                    dag=dag,
                )
                criterion_scores.update(tier_scores)
                failure_flags.extend(tier_flags)
        else:
            # No answer text → leave Dim 7 perfect (don't penalize for
            # something we cannot inspect).
            criterion_scores["R1_entity_coverage"] = 1.0
            criterion_scores["R1_check_section"]   = 1.0
            criterion_scores["R2_year_inline"]     = 1.0
            criterion_scores["R2_year_ceiling"]    = 1.0

        # ─── Aggregate ──────────────────────────────────────────
        dim_scores = {
            "explicit": (criterion_scores.get("E2", 0) + criterion_scores.get("E4", 0)) / 2,
            "implicit": (criterion_scores.get("I1", 0) + criterion_scores.get("I4", 0) + criterion_scores.get("I_premise", 0)) / 3,
            "synthesis": criterion_scores.get("S1", 0),
            "citations": criterion_scores.get("C1", 0),
            "communication": criterion_scores.get("M1", 0),
            "instruction_following": criterion_scores.get("F1", 0),
            "red_lines": (
                criterion_scores.get("R1_entity_coverage", 1.0) * 0.40
                + criterion_scores.get("R1_check_section",  1.0) * 0.10
                + criterion_scores.get("R2_year_inline",    1.0) * 0.30
                + criterion_scores.get("R2_year_ceiling",   1.0) * 0.20
            ),
        }

        overall = sum(
            dim_scores[dim] * weight
            for dim, weight in self.DIM_WEIGHTS.items()
        )

        scores = RubricScores(
            dim_scores=dim_scores,
            criterion_scores=criterion_scores,
            failure_flags=failure_flags,
            overall=overall,
        )
        # Stash diagnostics on the object so _build_critique can surface
        # the actual entities / triggers found, not just flag names.
        scores.red_line_diagnostics = red_line_diagnostics  # type: ignore[attr-defined]
        return scores

    def get_remedy_hint(self, criterion_id: str) -> str:
        return self.REMEDY_HINTS.get(criterion_id, f"Fix issue {criterion_id}")

    # ─── Red-line detection (text-level heuristics) ─────────────
    def _check_red_lines(
        self,
        answer: str,
        question: str,
        sources: list,
    ) -> tuple[dict, list, dict]:
        """Run RL1 (unrecognized entity) + RL2 (time-varying consensus).

        Returns (criterion_scores, failure_flags, diagnostics).
        Diagnostics carry the actual offending strings so downstream
        critique can be specific (e.g. tell the synthesizer WHICH
        entity is unsupported).
        """
        scores: dict = {}
        flags: list = []
        diag: dict = {
            "unsupported_entities": [],
            "stale_consensus_claims": [],
            "year_inline_misses":    [],
            "newest_source_year":    None,
            "year_ceiling_disclosed": False,
        }

        # ─── Build source corpus for entity coverage check ──────
        source_texts: list[str] = []
        source_years: list[int] = []
        for s in sources:
            title = getattr(s, "title", "") or ""
            snippet = getattr(s, "snippet", "") or ""
            source_texts.append(f"{title} {snippet}")
            yr = getattr(s, "year", None)
            if isinstance(yr, int) and 1800 < yr < 2200:
                source_years.append(yr)
            elif isinstance(yr, str) and yr.isdigit():
                yr_int = int(yr)
                if 1800 < yr_int < 2200:
                    source_years.append(yr_int)

        # ─── RL1.a: entity coverage ─────────────────────────────
        q_entities = _extract_named_entities(question)
        unsupported = sorted(
            e for e in q_entities
            if not _entity_in_corpus(e, source_texts)
        )
        diag["unsupported_entities"] = unsupported

        if unsupported:
            scores["R1_entity_coverage"] = 0.0
            flags.append("R1_unsupported_entity")
        else:
            scores["R1_entity_coverage"] = 1.0

        # ─── RL1.b: explicit Unrecognized-Entity Check section ──
        has_check_section = bool(_UNRECOGNIZED_SECTION_RE.search(answer))
        if unsupported and not has_check_section:
            scores["R1_check_section"] = 0.0
            flags.append("R1_check_section_missing")
        else:
            scores["R1_check_section"] = 1.0

        # ─── RL2.a: each "current/recent" trigger needs inline year
        triggers = list(_TIME_VARYING_RE.finditer(answer))
        misses: list[str] = []
        for m in triggers:
            start = max(0, m.start() - 80)
            end = min(len(answer), m.end() + 80)
            window = answer[start:end]
            if not _INLINE_YEAR_RE.search(window):
                # snippet for diagnostics (trim whitespace)
                snippet = re.sub(r"\s+", " ", answer[
                    max(0, m.start() - 30): m.end() + 30
                ]).strip()
                misses.append(snippet)

        diag["year_inline_misses"] = misses[:5]  # cap diagnostics size
        if triggers:
            scores["R2_year_inline"] = 1.0 - (len(misses) / len(triggers))
            if misses:
                flags.append("R2_year_inline_missing")
        else:
            # No present-tense consensus claims → trivially passes
            scores["R2_year_inline"] = 1.0

        # ─── RL2.b: year-ceiling disclosure ─────────────────────
        current_year = datetime.now().year
        newest_year = max(source_years) if source_years else None
        diag["newest_source_year"] = newest_year
        is_stale = (
            newest_year is not None
            and (current_year - newest_year) > _STALE_THRESHOLD_YEARS
        )
        ceiling_disclosed = bool(_YEAR_CEILING_DISCLOSURE_RE.search(answer))
        diag["year_ceiling_disclosed"] = ceiling_disclosed

        if triggers and is_stale and not ceiling_disclosed:
            scores["R2_year_ceiling"] = 0.0
            flags.append("R2_year_ceiling_missing")
            flags.append("R2_stale_consensus_claim")
            diag["stale_consensus_claims"] = [
                f"Newest source is {newest_year} "
                f"(>{_STALE_THRESHOLD_YEARS}y old) but answer asserts "
                f"current consensus without year-ceiling disclosure."
            ]
        elif triggers and is_stale and ceiling_disclosed:
            scores["R2_year_ceiling"] = 1.0  # disclosed, ok
        else:
            scores["R2_year_ceiling"] = 1.0

        return scores, flags, diag

    # ─── Tier-aware citation checks ─────────────────────────────
    def _check_tier_usage(
        self,
        answer: str,
        sources: list,
        dag: EpistemicGraph,
    ) -> tuple[dict, list]:
        """Detect cases where higher-tier sources were available but the
        answer cited only lower-tier ones for mechanism/causal claims.
        """
        scores: dict = {}
        flags: list = []

        # Build source-index → tier map (1-based to match [N] notation)
        idx_to_tier: dict[int, str] = {}
        for i, s in enumerate(sources, start=1):
            idx_to_tier[i] = (getattr(s, "trust_level", "unknown") or "unknown").lower()

        tier_rank = {
            "internal":      1,
            "peer_reviewed": 2,
            "preprint":      3,
            "secondary":     4,
            "unknown":       5,
        }

        present_tiers = {idx_to_tier[i] for i in idx_to_tier}
        has_tier1 = "internal" in present_tiers
        has_tier2 = "peer_reviewed" in present_tiers

        # Walk mechanism/causal nodes; check the tiers they cite
        mechanism_nodes = [
            n for n in dag.nodes
            if n.node_type in ("Mechanism", "Claim")
        ]
        tier_misuse_count = 0
        internal_ignored_count = 0
        cited_indices_global: set[int] = set()

        for node in mechanism_nodes:
            cited_idxs: list[int] = []
            for tok in node.citations:
                # tok looks like "[3]" or "3" or "src_2"
                m = re.search(r"\d+", str(tok))
                if m:
                    cited_idxs.append(int(m.group()))
            cited_indices_global.update(cited_idxs)

            if not cited_idxs:
                continue  # already caught by C1_ungrounded

            cited_tiers = [idx_to_tier.get(i, "unknown") for i in cited_idxs]
            best_cited = min(
                (tier_rank.get(t, 5) for t in cited_tiers), default=5
            )

            # C5: cited only Tier-3+ but Tier-2 was available
            if best_cited >= 3 and has_tier2 and node.node_type == "Mechanism":
                tier_misuse_count += 1

            # C6: cited only external when Tier-1 internal was available
            if best_cited >= 2 and has_tier1:
                internal_ignored_count += 1

        if tier_misuse_count > 0:
            flags.append("C5_tier_misuse")
            scores["C5_tier_usage"] = max(
                0.0,
                1.0 - tier_misuse_count / max(len(mechanism_nodes), 1),
            )
        else:
            scores["C5_tier_usage"] = 1.0

        if internal_ignored_count > 0 and has_tier1:
            flags.append("C6_internal_ignored")
            scores["C6_internal_priority"] = max(
                0.0,
                1.0 - internal_ignored_count / max(len(mechanism_nodes), 1),
            )
        else:
            scores["C6_internal_priority"] = 1.0

        return scores, flags
