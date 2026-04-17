"""
Rubric Scorer: Score an EU-DAG against the 6-dimension structural rubric.
Mix of structural (graph query) and semantic (simple heuristic) checks.
"""

from models import EpistemicGraph, RubricScores


class RubricScorer:
    """
    6 维 rubric scorecard:
      Dim 1: Explicit Criteria Coverage (0.20)
      Dim 2: Implicit Criteria & Depth (0.20)
      Dim 3: Synthesis Quality (0.20)
      Dim 4: Citation & Evidence Grounding (0.15)
      Dim 5: Communication Quality (0.10)
      Dim 6: Instruction Following (0.15)
    """

    DIM_WEIGHTS = {
        "explicit": 0.20,
        "implicit": 0.20,
        "synthesis": 0.20,
        "citations": 0.15,
        "communication": 0.10,
        "instruction_following": 0.15,
    }

    REMEDY_HINTS = {
        "E2_no_verdict": "Add a Verdict section that directly answers the root question with an explicit stance",
        "E3_verdict_stance": "The verdict must take a position (yes/no/partially), not just enumerate",
        "S1_no_synthesis": "Add a Cross-Cutting Synthesis section connecting ≥2 evidence bodies",
        "S2_unresolved_tensions": "When claims contradict, add a resolution node explaining the discrepancy",
        "C1_ungrounded": "Add citations to all Claim and Mechanism nodes; if no source exists, state it explicitly",
        "C3_low_quality_source": "Replace YouTube/blog citations with peer-reviewed sources for mechanism claims",
        "C4_inconsistent_format": "Standardize all citations to [N] format",
        "F2_premature_abstention": "Instead of 'no evidence found', try alternative search terms or state the limitation explicitly",
        "I4_no_alternatives": "Name at least one competing explanation for the core mechanism",
    }

    def score(self, dag: EpistemicGraph, question: str) -> RubricScores:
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

        # ─── Dim 2: Implicit Criteria ───────────────────────────
        has_boundary = any(n.node_type == "Boundary" for n in dag.nodes)
        criterion_scores["I1"] = 1.0 if has_boundary else 0.0

        has_contradicts = any(e.edge_type == "contradicts" for e in dag.edges)
        criterion_scores["I4"] = 1.0 if has_contradicts else 0.0
        if not has_contradicts:
            failure_flags.append("I4_no_alternatives")

        has_premise = any(n.node_type == "PremiseCheck" for n in dag.nodes)
        criterion_scores["I_premise"] = 1.0 if has_premise else 0.0

        # ─── Dim 3: Synthesis ───────────────────────────────────
        synth_edges = [e for e in dag.edges if e.edge_type == "synthesizes"]
        criterion_scores["S1"] = min(1.0, len(synth_edges) / 2)
        if len(synth_edges) == 0:
            failure_flags.append("S1_no_synthesis")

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
        node_count = len(dag.nodes)
        if 8 <= node_count <= 30:
            criterion_scores["F1"] = 1.0
        elif node_count < 8:
            criterion_scores["F1"] = 0.5
        else:
            criterion_scores["F1"] = max(0.0, 1.0 - (node_count - 30) / 20)

        # ─── Aggregate ──────────────────────────────────────────
        dim_scores = {
            "explicit": (criterion_scores.get("E2", 0) + criterion_scores.get("E4", 0)) / 2,
            "implicit": (criterion_scores.get("I1", 0) + criterion_scores.get("I4", 0) + criterion_scores.get("I_premise", 0)) / 3,
            "synthesis": criterion_scores.get("S1", 0),
            "citations": criterion_scores.get("C1", 0),
            "communication": criterion_scores.get("M1", 0),
            "instruction_following": criterion_scores.get("F1", 0),
        }

        overall = sum(
            dim_scores[dim] * weight
            for dim, weight in self.DIM_WEIGHTS.items()
        )

        return RubricScores(
            dim_scores=dim_scores,
            criterion_scores=criterion_scores,
            failure_flags=failure_flags,
            overall=overall,
        )

    def get_remedy_hint(self, criterion_id: str) -> str:
        return self.REMEDY_HINTS.get(criterion_id, f"Fix issue {criterion_id}")
