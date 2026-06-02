import dataclasses
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from researchrubrics_harness.evaluators import run_evaluation_gate, validate_hidden_info, validate_openness
from researchrubrics_harness.evaluators.level_language_validator import validate_level_language
from researchrubrics_harness.harnessruntime import (
    GraphNode,
    Reference,
    TaskBundle,
    build_visible_context,
    load_task_bundle_pair,
)
from researchrubrics_harness.harnessruntime.contracts import EvalReport
from researchrubrics_harness.harnessruntime.llm_runtime import (
    DIMENSION_GENERATION_PLAN,
    build_dimension_generation_prompt,
    fallback_tool_decision_from_context,
    parse_json_object_with_format_repair,
    targeted_repair_after_eval,
)
from researchrubrics_harness.hook import TraceWriter
from researchrubrics_harness.memory import RunMemory, SkillMemoryStore
from researchrubrics_harness.skillregistry import SkillProposal, SkillRegistry
from researchrubrics_harness.tools import load_tool_call_config, mcp_call_for, resolve_tool


def make_rubric(index, dim_code, polarity="positive", level="must", openness="semi_open"):
    concept = f"{dim_code.lower()}concept{index}"
    return {
        "id": f"{dim_code}-{index}",
        "dimension": {
            "EC": "Explicit Criteria",
            "SI": "Synthesis of Information",
            "CQ": "Communication Quality",
            "IF": "Instruction Following",
            "RC": "References & Citation",
        }[dim_code],
        "dimension_code": dim_code,
        "polarity": polarity,
        "level": level,
        "openness_level": openness,
        "constraint_strength": "hard" if level == "must" else "soft",
        "source_rubrics": ["R1"] if level == "must" else ["R2"],
        "query_anchors": ["core scientific question"],
        "evidence_nodes": ["evidence_1"],
        "evidence_refs": ["ref_1"],
        "external_knowledge_allowed": True,
        "criterion": f"The response evaluates {concept} observable scientific behavior with testable reasoning.",
        "scoring_note": "Credit scientifically reasonable methods beyond the graph when they fit the query and do not contradict visible facts.",
        "failure_mode": f"Treats unsupported {concept} assertion as enough evidence.",
    }


def make_25_rubrics():
    rubrics = []
    counts = {"EC": 9, "SI": 6, "CQ": 4, "IF": 3, "RC": 3}
    for dim_code, count in counts.items():
        for index in range(1, count + 1):
            rubrics.append(make_rubric(index, dim_code))

    negative_concepts = [
        "fabricates invisible citation metadata and unsupported paper claims",
        "converts correlation into causal proof without controls",
        "ignores confounding from surface area and mass transport",
        "states candidate graph hypotheses as established conclusions",
    ]
    for rubric, negative_concept in zip(rubrics[-4:], negative_concepts):
        rubric["polarity"] = "negative"
        rubric["constraint_strength"] = "medium"
        rubric["criterion"] = f"The response {negative_concept}."
        rubric["failure_mode"] = f"Serious failure: {negative_concept}."

    for rubric in rubrics[10:19]:
        rubric["level"] = "nice"
        rubric["openness_level"] = "open"
        rubric["constraint_strength"] = "soft"

    return rubrics


class HarnessContractTest(unittest.TestCase):
    def setUp(self):
        self.bundle = TaskBundle(
            task_id="task_1",
            query="Can the mechanism claim be distinguished from surface area confounding?",
            expert_rubrics=[{"id": "R1", "criterion": "Distinguish mechanism from confounding."}],
            graph_nodes={"evidence_1": GraphNode(node_id="evidence_1", text="Visible soft evidence.")},
            references={"ref_1": Reference(ref_id="ref_1", metadata={"title": "Visible ref"})},
        )

    def test_evaluation_gate_accepts_complete_visible_open_rubrics(self):
        report = run_evaluation_gate(make_25_rubrics(), self.bundle)

        self.assertTrue(report.passed, [issue.to_dict() for issue in report.issues])
        self.assertEqual(report.metrics["error_count"], 0)

    def test_hidden_info_validator_rejects_invisible_ref_and_node(self):
        bad = make_rubric(1, "EC")
        bad["evidence_refs"] = ["ref_2"]
        bad["evidence_nodes"] = ["evidence_2"]

        issues = validate_hidden_info([bad], build_visible_context(self.bundle))

        self.assertEqual(len([issue for issue in issues if issue.severity == "error"]), 2)

    def test_hidden_info_validator_ignores_ref_id_placeholder_text(self):
        rubric = make_rubric(1, "EC")
        rubric["scoring_note"] = "Do not require a specific ref_id; 不要求引用特定ref_id；ref_1 may be used as visible provenance."

        issues = validate_hidden_info([rubric], build_visible_context(self.bundle))

        self.assertEqual(issues, [])

    def test_targeted_repair_cleans_post_budget_policy_issues(self):
        rubric = make_rubric(1, "EC", level="nice", openness="open")
        rubric["evidence_refs"] = ["ref_2", "ref_1"]
        rubric["criterion"] = "The response must explain the comparison logic."
        rubric["scoring_note"] = "必须说明依据；不得因图外合理方法扣分。"
        rubric["failure_mode"] = "若未覆盖则不得分。"
        candidate = {"rubrics": [rubric]}
        report = run_evaluation_gate(candidate, self.bundle)

        repaired = targeted_repair_after_eval(candidate, report, self.bundle)

        self.assertEqual(repaired["rubrics"][0]["evidence_refs"], ["ref_1"])
        self.assertEqual(validate_hidden_info(repaired, build_visible_context(self.bundle)), [])
        self.assertEqual(validate_level_language(repaired), [])
        self.assertEqual(validate_openness(repaired), [])

    def test_dimension_generation_is_single_pass_with_criterion_template(self):
        self.assertTrue(all(target == candidates for _, target, candidates, _, _ in DIMENSION_GENERATION_PLAN))

        prompt = build_dimension_generation_prompt(
            {
                "task_id": "task_1",
                "query": "Compare tools.",
                "visible_facts": ["fact"],
                "soft_evidence": [],
                "hypotheses_to_test": [],
                "forbidden_claims": [],
                "reference_visibility_map": {"ref_1": {"visible_to_agent": True}},
                "graph_node_ids_visible_as_soft_evidence": ["evidence_1"],
            },
            dimension_code="EC",
            target_final_count=9,
            candidate_count=9,
            negative_count=2,
        )

        self.assertIn("一次性完整生成", prompt)
        self.assertIn('positive criterion 模板: "The response', prompt)
        self.assertIn("claim_key 必须全部不同", prompt)

    def test_json_repair_handles_missing_commas_between_members(self):
        raw = """
        {
          "known_enough_from_bundle": true
          "tool_needed": false,
          "tool_calls": []
          "reason": "bundle is enough"
        }
        """

        parsed, repairs = parse_json_object_with_format_repair(raw)

        self.assertTrue(parsed["known_enough_from_bundle"])
        self.assertFalse(parsed["tool_needed"])
        self.assertIn("inserted_missing_commas_between_json_members", repairs)

    def test_json_repair_escapes_unescaped_inner_string_quotes(self):
        # Models emit ASCII quotes for emphasis inside Chinese text without escaping
        # them, e.g. 对"食用微生物组"设想 — json.loads aborts with "Expecting ','".
        raw = (
            '{"criterion": "能够评估对"食用微生物组"设想的支持力度",'
            ' "id": "SI-1", "refs": ["R1", "R2"]}'
        )

        parsed, repairs = parse_json_object_with_format_repair(raw)

        self.assertEqual(parsed["criterion"], '能够评估对"食用微生物组"设想的支持力度')
        self.assertEqual(parsed["refs"], ["R1", "R2"])
        self.assertIn("escaped_inner_string_quotes", repairs)

    def test_json_repair_escapes_inner_quotes_flanked_by_cjk_punctuation(self):
        # Emphasis quote followed by a CJK period/comma rather than an ideograph,
        # e.g. …断言"支持"或"不支持"。每类… — the closing 不支持" touches 。(U+3002),
        # which must also count as a word boundary or the quote stays unescaped.
        raw = (
            '{"scoring_note": "而非笼统断言"支持"或"不支持"。每类须区分",'
            ' "id": "RC-1"}'
        )

        parsed, repairs = parse_json_object_with_format_repair(raw)

        self.assertEqual(parsed["scoring_note"], '而非笼统断言"支持"或"不支持"。每类须区分')
        self.assertIn("escaped_inner_string_quotes", repairs)

    def test_json_repair_leaves_structural_quotes_untouched(self):
        raw = '{"id":"SI-1","refs":["R1","R2"],"n":5,"zh":"纯中文值无内嵌"}'

        parsed, repairs = parse_json_object_with_format_repair(raw)

        self.assertEqual(
            parsed,
            {"id": "SI-1", "refs": ["R1", "R2"], "n": 5, "zh": "纯中文值无内嵌"},
        )
        self.assertNotIn("escaped_inner_string_quotes", repairs)

    def test_json_repair_allows_raw_control_chars_in_strings(self):
        # Multi-line criterion: model emits a literal newline / tab inside a string
        # value (json.loads default rejects with "Invalid control character").
        raw = '{"criterion": "第一行' + chr(10) + "第二行" + chr(9) + '缩进", "id": "X"}'

        parsed, _ = parse_json_object_with_format_repair(raw)

        self.assertEqual(parsed["criterion"], "第一行\n第二行\t缩进")

    def test_json_repair_escapes_invalid_backslash_escapes(self):
        # Scientific/LaTeX content: raw \mu \Delta are illegal JSON escapes.
        raw = '{"criterion": "阈值 ' + chr(92) + "mu g/mL 与 " + chr(92) + 'Delta G", "id": "X"}'

        parsed, repairs = parse_json_object_with_format_repair(raw)

        self.assertEqual(parsed["criterion"], "阈值 \\mu g/mL 与 \\Delta G")
        self.assertIn("escaped_invalid_backslash_escapes", repairs)

    def test_json_repair_preserves_valid_backslash_escapes(self):
        # Already-correct \n / \\ / \uXXXX must survive the invalid-escape repair.
        raw = (
            '{"nl": "a' + chr(92) + 'nb", "bs": "p' + chr(92) + chr(92) + "q\","
            ' "uni": "' + chr(92) + 'u03b1"}'
        )

        parsed, _ = parse_json_object_with_format_repair(raw)

        self.assertEqual(parsed, {"nl": "a\nb", "bs": "p\\q", "uni": "α"})

    def test_task_analysis_parse_fallback_is_bundle_first_no_tool(self):
        decision = fallback_tool_decision_from_context(
            {
                "query": "Compare candidate burden and recall.",
                "expert_rubrics": [{"criterion": "Use recall and precision."}],
                "graph": {"nodes": {"evidence_1": {"text": "Visible evidence."}}},
            },
            error="bad json",
        )

        self.assertFalse(decision["tool_needed"])
        self.assertEqual(decision["tool_calls"], [])
        self.assertIn("Compare candidate burden", decision["task_analysis"]["visible_facts"][0])

    def test_openness_validator_rejects_graph_answer_boundary(self):
        bad = make_rubric(1, "SI", level="nice", openness="open")
        bad["criterion"] = "The response must mention the graph node evidence_1 or should be penalized."

        issues = validate_openness([bad])

        self.assertTrue(any(issue.severity == "error" for issue in issues))
        self.assertTrue(any(issue.severity == "warning" for issue in issues))

    def test_trace_memory_and_skill_gates_are_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            trace = TraceWriter(Path(tmp) / "run")
            event = trace.write_event("on_context_built", {"task_id": "task_1"}, artifact_name="context_snapshot.json")
            self.assertIn("artifact_hash", event)

            run_memory = RunMemory(run_id="run_1")
            self.assertEqual(run_memory.add("repair", "avoid hidden refs")["run_id"], "run_1")

            passing_report = run_evaluation_gate(make_25_rubrics(), self.bundle)
            memory_store = SkillMemoryStore(Path(tmp) / "memory")
            accepted = memory_store.request_write("failure_mode", {"pattern": "hidden refs"}, passing_report)
            self.assertTrue(accepted["accepted"])

            registry = SkillRegistry(Path(tmp) / "skills")
            proposal = SkillProposal(
                name="avoid-hidden-ref-rubrics",
                version="0.1.0",
                trigger_conditions=["rubric contains ref_id"],
                executable_steps=["check refs visibility before accepting the rubric"],
                learned_failures=["models may copy invisible ref ids into scoring criteria"],
                risk_level="high",
            )
            self.assertTrue(registry.propose(proposal)["accepted"])
            report = registry.promotion_report(
                proposal,
                {
                    "schema_valid": True,
                    "replay_eval_passed": True,
                    "no_hidden_info_dependency": True,
                    "no_openness_regression": True,
                    "versioned": True,
                },
            )
            self.assertFalse(report["promotable"])
            self.assertIn("human_review", report["missing_requirements"])
            self.assertFalse(report["agent_may_directly_promote"])

    def test_tool_call_contract_exposes_search_and_browse(self):
        config = load_tool_call_config()

        self.assertEqual(set(config["tools"]), {"search", "browse"})
        self.assertEqual(resolve_tool("search")["mcp"]["server_name"], "tool-serper-search")
        self.assertEqual(resolve_tool("search")["mcp"]["tool_name"], "google_search")
        self.assertEqual(resolve_tool("browse")["mcp"]["server_name"], "tool-jina-scrape")
        self.assertEqual(resolve_tool("browse")["mcp"]["tool_name"], "scrape_and_extract_info")
        self.assertEqual(
            mcp_call_for("search", {"q": "mechanism evidence"}),
            {
                "server_name": "tool-serper-search",
                "tool_name": "google_search",
                "arguments": {"q": "mechanism evidence"},
            },
        )

    def test_real_taskbundle_pair_runs_runtime_eval_trace_flow(self):
        harness_root = Path(__file__).resolve().parents[1]
        query_path = (
            harness_root
            / "taskbundle"
            / "query_rubrics"
            / "000_MEN_ leveraging explainable multimodal encoding network for precision prediction of CYP450 inhibitors_2025.json"
        )
        citation_path = (
            harness_root
            / "taskbundle"
            / "citation"
            / "000_MEN_ leveraging explainable multimodal encoding network for precision prediction of CYP450 inhibitors_2025.json"
        )

        bundle = load_task_bundle_pair(query_path, citation_path, record_index=0)
        visible_context = build_visible_context(bundle)

        self.assertIn("42 位点伪序列", bundle.query)
        self.assertGreaterEqual(len(bundle.expert_rubrics), 4)
        self.assertIn("evidence_1", bundle.visible_graph_node_ids)
        self.assertIn("ref_1", bundle.visible_ref_ids)

        report = run_evaluation_gate(make_25_rubrics(), bundle)
        self.assertTrue(report.passed, [issue.to_dict() for issue in report.issues])

        with tempfile.TemporaryDirectory() as tmp:
            trace = TraceWriter(Path(tmp) / "real_bundle_run")
            trace.write_event("on_task_loaded", {"task_id": bundle.task_id, "query_chars": len(bundle.query)})
            trace.write_event("on_context_built", visible_context.to_dict(), artifact_name="context_snapshot.json")
            trace.write_event("on_candidate_generated", {"rubrics": make_25_rubrics()}, artifact_name="candidates.json")
            trace.write_event("on_eval_completed", report.to_dict(), artifact_name="eval_report.json")

            memory_store = SkillMemoryStore(Path(tmp) / "memory")
            accepted = memory_store.request_write(
                "failure_mode",
                {"task_id": bundle.task_id, "pattern": "hidden refs must be checked against visible citation metadata"},
                report,
            )
            self.assertTrue(accepted["accepted"])


    # ------------------------------------------------------------------
    # degraded signal tests
    # ------------------------------------------------------------------

    def test_eval_report_degraded_false_by_default(self):
        """EvalReport.degraded is False and absent from to_dict() in the normal path."""
        report = run_evaluation_gate(make_25_rubrics(), self.bundle)

        self.assertFalse(report.degraded)
        d = report.to_dict()
        self.assertNotIn("degraded", d, "degraded must be absent when repair ran normally")

    def test_eval_report_degraded_true_surfaces_in_to_dict(self):
        """When repair is skipped we promote degraded=True to the eval_report top level."""
        base_report = run_evaluation_gate(make_25_rubrics(), self.bundle)

        # Simulate the runtime stamping the report as degraded (via dc_replace so the
        # original candidate_report is not mutated).
        degraded_report = dataclasses.replace(base_report, degraded=True)

        # Original is untouched
        self.assertFalse(base_report.degraded)
        self.assertNotIn("degraded", base_report.to_dict())

        # Degraded copy surfaces the flag
        self.assertTrue(degraded_report.degraded)
        d = degraded_report.to_dict()
        self.assertIn("degraded", d, "degraded must appear in eval_report top level")
        self.assertTrue(d["degraded"])

    def test_degraded_report_rejected_by_memory_gate(self):
        """SkillMemoryStore must refuse writes when the report is degraded."""
        base_report = run_evaluation_gate(make_25_rubrics(), self.bundle)
        degraded_report = dataclasses.replace(base_report, degraded=True)

        with tempfile.TemporaryDirectory() as tmp:
            store = SkillMemoryStore(Path(tmp) / "memory")
            result = store.request_write("failure_mode", {"pattern": "test"}, degraded_report)

        # A degraded report is not trusted — memory gate must reject it even if
        # the underlying passed=True field was set before degradation.
        self.assertFalse(result["accepted"])


if __name__ == "__main__":
    unittest.main()
