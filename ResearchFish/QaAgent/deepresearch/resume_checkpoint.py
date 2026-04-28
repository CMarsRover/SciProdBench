#!/usr/bin/env python3
"""
Resume and continue a paused/stuck trajectory checkpoint.

This script:
1. Loads a checkpoint file
2. Extracts recommended secondary searches from the answer
3. Executes parallel deep searches
4. Re-synthesizes with expanded source set
5. Saves the updated checkpoint

Usage:
    python resume_checkpoint.py <checkpoint_path> [--max-iters N]
"""

import asyncio
import json
import sys
import os
from pathlib import Path
from datetime import datetime

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from retriever import ScienceRetriever, RetrievedSource
from synthesizer import ResearchSynthesizer
from eu_extractor import EUExtractor
from rubric_scorer import RubricScorer
from models import Trajectory, EvolutionAction, Decision, RubricScores, QualityTier
from main import extract_recommended_searches, Config, EvolutionEngine, store


def load_checkpoint(path: str) -> Trajectory:
    """Load a trajectory from checkpoint JSON."""
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Reconstruct last_sources
    last_sources = []
    for src_repr in data.get('last_sources', []):
        # Parse the RetrievedSource repr string
        if isinstance(src_repr, str) and src_repr.startswith('RetrievedSource'):
            # Extract fields from repr - this is hacky but works for this format
            import re
            url_match = re.search(r"url='([^']*)'", src_repr)
            title_match = re.search(r"title='([^']*)'", src_repr)
            snippet_match = re.search(r"snippet='([^']*)'", src_repr)
            year_match = re.search(r"year=(\d+|None)", src_repr)
            trust_match = re.search(r"trust_level='([^']*)'", src_repr)

            last_sources.append(RetrievedSource(
                url=url_match.group(1) if url_match else "",
                title=title_match.group(1) if title_match else "",
                snippet=snippet_match.group(1) if snippet_match else "",
                year=int(year_match.group(1)) if year_match and year_match.group(1) != 'None' else None,
                trust_level=trust_match.group(1) if trust_match else "unknown",
            ))
        elif isinstance(src_repr, dict):
            last_sources.append(RetrievedSource(**src_repr))

    # Reconstruct scores
    scores = None
    if data.get('scores'):
        scores = RubricScores(
            dim_scores=data['scores'].get('dim_scores', {}),
            criterion_scores=data['scores'].get('criterion_scores', {}),
            failure_flags=data['scores'].get('failure_flags', []),
            overall=data['scores'].get('overall', 0.0),
        )

    # Reconstruct decisions
    decisions = []
    for d in data.get('decision_log', []):
        if isinstance(d, str):
            # Parse Decision repr
            import re
            iter_match = re.search(r"iter=(\d+)", d)
            action_match = re.search(r"action=<EvolutionAction\.(\w+):", d)
            rule_match = re.search(r"rule_fired=(\d+)", d)
            decisions.append(Decision(
                iter=int(iter_match.group(1)) if iter_match else 0,
                action=EvolutionAction[action_match.group(1)] if action_match else EvolutionAction.RUN,
                rule_fired=int(rule_match.group(1)) if rule_match else 0,
            ))
        elif isinstance(d, dict):
            decisions.append(Decision(
                iter=d.get('iter', 0),
                action=EvolutionAction(d.get('action', 'RUN')),
                rule_fired=d.get('rule_fired', 0),
                triggering_signals=d.get('triggering_signals', []),
                timestamp=d.get('timestamp', ''),
            ))

    tau = Trajectory(
        id=data['id'],
        Q=data['Q'],
        Q_history=data.get('Q_history', []),
        A=data.get('A'),
        A_history=data.get('A_history', []),
        scores=scores,
        score_history=data.get('score_history', []),
        failure_flags=set(data.get('failure_flags', [])) if data.get('failure_flags') else None,
        decision_log=decisions,
        critiques=data.get('critiques', []),
        iter=data.get('iter', 0),
        max_iters=data.get('max_iters', 10),  # Increase default
        emit_threshold=data.get('emit_threshold', 0.8),
        status=data.get('status', 'running'),
        seed_paper_context=data.get('seed_paper_context'),
        last_sources=last_sources,
        recommended_searches=data.get('recommended_searches', []),
        deep_search_executed=data.get('deep_search_executed', False),
    )

    return tau


def save_checkpoint(tau: Trajectory, path: str):
    """Save trajectory to checkpoint JSON."""
    data = {
        'id': tau.id,
        'Q': tau.Q,
        'Q_history': tau.Q_history,
        'A': tau.A,
        'A_history': tau.A_history,
        'citations': [repr(c) for c in (tau.citations or [])],
        'DAG': tau.DAG.summary() if tau.DAG else None,
        'scores': tau.scores.to_dict() if tau.scores else None,
        'score_history': tau.score_history,
        'failure_flags': list(tau.failure_flags) if tau.failure_flags else [],
        'decision_log': [d.to_dict() for d in tau.decision_log],
        'critiques': tau.critiques,
        'iter': tau.iter,
        'max_iters': tau.max_iters,
        'emit_threshold': tau.emit_threshold,
        'status': tau.status,
        'quality_tier': tau.quality_tier.value if tau.quality_tier else None,
        'training_tuples': tau.training_tuples,
        'seed_paper_context': tau.seed_paper_context,
        'error': tau.error,
        'dag_parse_failed': tau.dag_parse_failed,
        'dag_parse_error': tau.dag_parse_error,
        'last_sources': [repr(s) for s in tau.last_sources],
        'recommended_searches': tau.recommended_searches,
        'deep_search_executed': tau.deep_search_executed,
        'created_at': tau.created_at,
        'resumed_at': datetime.utcnow().isoformat(),
    }

    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


async def run_deep_search(tau: Trajectory) -> Trajectory:
    """Execute deep search with recommended queries."""
    retriever = ScienceRetriever(Config)
    synthesizer = ResearchSynthesizer(Config)
    extractor = EUExtractor(Config)
    scorer = RubricScorer()

    # Extract recommended searches if not already done
    if not tau.recommended_searches and tau.A:
        tau.recommended_searches = extract_recommended_searches(tau.A)

    if not tau.recommended_searches:
        print("No recommended searches found in answer.")
        return tau

    print(f"\n{'='*60}")
    print(f"Found {len(tau.recommended_searches)} recommended searches:")
    for i, q in enumerate(tau.recommended_searches, 1):
        print(f"  {i}. {q}")
    print(f"{'='*60}\n")

    # Execute parallel searches
    print("Executing parallel searches...")
    search_tasks = []
    for query in tau.recommended_searches:
        search_tasks.append(
            retriever.search(
                query=query,
                engines=["serper", "semantic_scholar"],
                max_results=5,
                exclude_urls=[s.url for s in tau.last_sources],
            )
        )

    results_nested = await asyncio.gather(*search_tasks, return_exceptions=True)

    # Merge results
    all_new_sources = []
    seen_titles = {s.title.lower().strip()[:80] for s in tau.last_sources}

    for i, result in enumerate(results_nested):
        query = tau.recommended_searches[i]
        if isinstance(result, Exception):
            print(f"  ✗ Search '{query[:50]}...' failed: {result}")
            continue

        new_count = 0
        for src in result:
            title_key = src.title.lower().strip()[:80]
            if title_key not in seen_titles:
                seen_titles.add(title_key)
                all_new_sources.append(src)
                new_count += 1

        print(f"  ✓ Search '{query[:50]}...' → {new_count} new sources")

    # Sort by citations
    all_new_sources.sort(key=lambda s: s.cited_by or 0, reverse=True)
    new_sources = all_new_sources[:15]

    print(f"\n{'='*60}")
    print(f"Total new sources found: {len(all_new_sources)}")
    print(f"Selected top {len(new_sources)} by citation count")
    print(f"{'='*60}\n")

    # Display new sources
    if new_sources:
        print("New sources retrieved:")
        for i, src in enumerate(new_sources[:10], 1):
            trust = src.trust_level or "unknown"
            year = src.year or "n.d."
            cited = src.cited_by or 0
            print(f"  [{i}] [{trust.upper()}] {src.title[:60]}...")
            print(f"      Year: {year} | Cited by: {cited}")

    # Combine sources
    combined_sources = tau.last_sources + new_sources
    tau.last_sources = combined_sources
    tau.deep_search_executed = True

    # Re-synthesize
    print(f"\n{'='*60}")
    print("Re-synthesizing with expanded source set...")
    print(f"{'='*60}\n")

    critique = {
        "deep_search_note": (
            f"Deep search executed with {len(tau.recommended_searches)} queries. "
            f"Found {len(new_sources)} new sources. "
            f"Total sources now: {len(combined_sources)}."
        ),
        "failed_dimensions": ["citations"],
        "specific_failures": [
            {"criterion_id": "C1", "score": 0.1, "expected_remedy": "Ground claims in new sources"}
        ],
    }
    tau.critiques.append(critique)

    answer, citations_raw = await synthesizer.generate(
        question=tau.Q,
        sources=combined_sources,
        mode="revise",
        prior_answer=tau.A,
        critique=critique,
    )

    tau.A = answer
    tau.A_history.append(answer)
    tau.citations = citations_raw
    tau.iter += 1

    # Re-extract recommended searches
    tau.recommended_searches = extract_recommended_searches(answer)

    # Parse DAG and score
    try:
        tau.DAG = await extractor.parse(answer, citations_raw)
        tau.dag_parse_failed = False
    except Exception as e:
        print(f"Warning: DAG parsing failed: {e}")
        tau.dag_parse_failed = True

    if not tau.dag_parse_failed:
        tau.scores = scorer.score(tau.DAG, tau.Q, answer=tau.A, sources=combined_sources)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)
        print(f"New score: {tau.scores.overall:.4f}")
    else:
        print("Warning: Could not compute score due to DAG parse failure")

    # Add decision log entry
    tau.decision_log.append(Decision(
        iter=tau.iter,
        action=EvolutionAction.DEEP_SEARCH,
        rule_fired=55,
        triggering_signals=list(tau.failure_flags) if tau.failure_flags else [],
        timestamp=datetime.utcnow().isoformat(),
    ))

    return tau


async def main():
    if len(sys.argv) < 2:
        print("Usage: python resume_checkpoint.py <checkpoint_path> [--max-iters N]")
        sys.exit(1)

    checkpoint_path = sys.argv[1]

    if not os.path.exists(checkpoint_path):
        print(f"Error: Checkpoint file not found: {checkpoint_path}")
        sys.exit(1)

    # Check for API keys
    if not Config.SERPER_API_KEY:
        print("Warning: SERPER_API_KEY not set. Search may fail.")
    if not Config.OPENAI_API_KEY:
        print("Error: OPENAI_API_KEY not set. Cannot proceed.")
        sys.exit(1)

    print(f"\n{'='*60}")
    print("Loading checkpoint...")
    print(f"{'='*60}\n")

    tau = load_checkpoint(checkpoint_path)

    print(f"Trajectory ID: {tau.id}")
    print(f"Current iteration: {tau.iter}")
    print(f"Current score: {tau.scores.overall if tau.scores else 'N/A'}")
    print(f"Status: {tau.status}")
    print(f"Deep search executed: {tau.deep_search_executed}")
    print(f"Existing sources: {len(tau.last_sources)}")

    # Run deep search
    tau = await run_deep_search(tau)

    # Save updated checkpoint
    output_path = checkpoint_path.replace('.json', '.deep_search.json')
    save_checkpoint(tau, output_path)

    print(f"\n{'='*60}")
    print(f"Checkpoint saved to: {output_path}")
    print(f"{'='*60}\n")

    # Print summary
    print("Summary:")
    print(f"  - Final score: {tau.scores.overall if tau.scores else 'N/A'}")
    print(f"  - Total iterations: {tau.iter}")
    print(f"  - Total sources: {len(tau.last_sources)}")
    print(f"  - Answer length: {len(tau.A or '')} chars")

    if tau.recommended_searches:
        print(f"\n  Note: {len(tau.recommended_searches)} new recommended searches in updated answer.")
        print("  Run this script again to execute them.")


if __name__ == "__main__":
    asyncio.run(main())
