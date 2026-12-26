import asyncio
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from EulerFlow.eval_rubric import config, judge
from EulerFlow.eval_rubric.run import evaluate, load_manifest, main, task_result
from EulerFlow.eval_rubric.scoring import aggregate, report_score


def row(axis="EC", score=1, polarity="positive", level="must", identifier="a"):
    return {"id": identifier, "axis": axis, "score": score, "polarity": polarity, "level": level, "success": True}


class ScoringTests(unittest.TestCase):
    def test_manifest_resolves_benchmark_rubrics_from_task_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            manifest = Path(folder) / "manifest.json"
            manifest.with_name("report.md").write_text("report", encoding="utf-8")
            shared = {"model": "m", "subject": "physics", "report_path": "report.md"}
            rr = {**shared, "query_id": "q_0f948913", "mode": "RR"}
            rre = {**shared, "query_id": "q_23aa37fc", "mode": "RRE", "verifier": 1}
            manifest.write_text(json.dumps({"tasks": [rr, rre]}), encoding="utf-8")
            tasks = load_manifest(manifest)
            dataset = Path(__file__).resolve().parents[3] / "benchmarks/sciprodbench/tasks"
            self.assertEqual(Path(tasks[0]["rubrics_path"]), dataset / "physics/RR/q_0f948913/rubrics.json")
            self.assertEqual(Path(tasks[1]["rubrics_path"]), dataset / "physics/RRE/q_23aa37fc/tests/rubrics/report_rubrics.json")
            for invalid in ({**rr, "mode": "RRE"}, {**rr, "subject": "chemistry"}, {**rr, "query_id": "unknown"}):
                manifest.write_text(json.dumps([invalid]), encoding="utf-8")
                with self.subTest(task=invalid), self.assertRaisesRegex(ValueError, invalid["query_id"]):
                    load_manifest(manifest)

    def test_cli_streaming_judge_then_offline_rescore(self):
        async def completion(**kwargs):
            self.assertTrue(kwargs["stream"])
            self.assertEqual(kwargs["base_url"], "https://judge.example/v1")
            self.assertNotIn("Task ID:", kwargs["messages"][1]["content"])
            return ["first", "second"]

        def build(chunks, messages):
            self.assertEqual(chunks, ["first", "second"])
            message = SimpleNamespace(content='{"verdicts":[{"id":"a","pass":true}]}')
            return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage={})

        mock_llm = SimpleNamespace(acompletion=completion, stream_chunk_builder=build)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "report.md").write_text("# Task Report\nTask ID: q\n\nbody", encoding="utf-8")
            item = {"id": "a", "axis": "EC", "level": "must", "polarity": "positive", "criterion": "test"}
            (root / "rubrics.json").write_text(json.dumps({"rubrics": [item]}), encoding="utf-8")
            task = {"model": "m", "subject": "physics", "query_id": "q", "mode": "RRE",
                    "report_path": "report.md", "rubrics_path": "rubrics.json", "verifier": 0}
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps([task]), encoding="utf-8")
            args = ["run", "--manifest", str(manifest), "--output-dir"]
            online, offline = root / "first", root / "second"
            with (
                patch.dict(sys.modules, {"litellm": mock_llm}),
                patch.object(config, "load_env", return_value=("https://judge.example/v1", "dummy")),
                patch.object(sys, "argv", [*args, str(online), "--max-attempts", "1"]),
            ):
                main()
            with (
                patch.object(config, "load_env", return_value=("https://judge.example/v1", None)),
                patch.object(sys, "argv", [*args, str(offline), "--verdicts", str(online / "verdicts.jsonl")]),
            ):
                main()
            for name in ("verdicts.jsonl", "task_scores.json", "summary.json"):
                self.assertEqual((online / name).read_bytes(), (offline / name).read_bytes())
            summary = json.loads((offline / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["m"]["domains"]["RRE"]["physics"], 0.5)

    def test_only_explicit_binary_judgments_are_accepted(self):
        for value in (True, 1, "pass", "true"):
            self.assertIs(judge._coerce_bool(value), True)
        for value in (False, 0, "fail", "false"):
            self.assertIs(judge._coerce_bool(value), False)
        for invalid in (None, -1, 0.5, 2, "partial pass", "not pass", "pass/fail"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                judge._coerce_bool(invalid)

    def test_manifest_checks_missing_flag_and_rubrics_before_judging(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            rubric = path.with_name("rubrics.json")
            path.with_name("report.md").write_text("report", encoding="utf-8")
            item = {"id": "a", "axis": "EC", "level": "must", "polarity": "positive", "criterion": "test"}
            task = {"model": "m", "subject": "physics", "query_id": "q", "mode": "RR",
                    "report_path": "report.md", "rubrics_path": rubric.name}
            rubric.write_text(json.dumps([item]), encoding="utf-8")
            path.write_text(json.dumps([dict(task, report_missing="false")]), encoding="utf-8")
            with self.assertRaisesRegex(TypeError, "report_missing"):
                load_manifest(path)
            path.write_text(json.dumps({"tasks": [task]}), encoding="utf-8")
            self.assertEqual(load_manifest(path)[0]["rubrics_path"], str(rubric.resolve()))
            for invalid in ([], [item, item], [dict(item, criterion=" ")], [dict(item, axis="unknown")]):
                rubric.write_text(json.dumps(invalid), encoding="utf-8")
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    load_manifest(path)

    def test_failed_negative_must_gates_entire_axis(self):
        rows = [row(), row(score=0, polarity="negative", identifier="b"), row(axis="SI", identifier="c")]
        self.assertAlmostEqual(report_score(rows), 0.35 / 0.60)

    def test_nice_weight_and_negative_penalty(self):
        rows = [row(), row(score=0, level="nice", identifier="b"), row(score=0, polarity="negative", level="nice", identifier="c")]
        self.assertAlmostEqual(report_score(rows), 0.60)

    def test_judge_failure_is_not_a_model_zero(self):
        with self.assertRaises(ValueError):
            report_score([{**row(), "success": False}])

    def test_task_verdicts_must_cover_the_whole_rubric(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rubrics.json"
            path.write_text(json.dumps({"rubrics": [
                {"id": "a", "dimension_code": "EC", "level": "must", "polarity": "positive", "criterion": "first"},
                {"id": "b", "dimension_code": "SI", "level": "must", "polarity": "positive", "criterion": "second"},
            ]}), encoding="utf-8")
            task = {"model": "model", "subject": "biology", "query_id": "qid", "mode": "RR", "rubrics_path": str(path)}
            with self.assertRaisesRegex(ValueError, "one-to-one"):
                task_result(task, [row()])

    def test_macro_weights_domains_not_task_counts(self):
        tasks = [
            {"model": "m", "subject": subject, "query_id": str(index), "mode": "RR", "report_score": value}
            for subject, count, value in [("biology", 10, 1), ("chemistry", 1, 0), ("computerscience", 1, 0), ("physics", 1, 0)]
            for index in range(count)
        ]
        result = aggregate(tasks)["m"]
        self.assertAlmostEqual(result["RR"], 0.25)
        self.assertIsNone(result["RRE"])
        self.assertIsNone(result["Overall"])

    def test_rre_missing_verifier_zeros_the_slot(self):
        tasks = [{"model": "m", "subject": subject, "query_id": subject, "mode": "RRE", "report_score": 1.0, "verifier": None}
                 for subject in ("biology", "chemistry", "computerscience", "physics")]
        self.assertEqual(aggregate(tasks)["m"]["RRE"], 0.0)

    def test_partial_domains_do_not_produce_published_overall(self):
        result = aggregate([{"model": "m", "subject": "biology", "query_id": "q", "mode": "RR", "report_score": 1.0}])["m"]
        self.assertIsNone(result["RR"])
        self.assertEqual(result["domains"]["RR"], {"biology": 1.0})

    def test_prompt_hides_scoring_and_construction_metadata(self):
        text = judge.build_dim_prompt([{"id": "a", "criterion": "criterion", "dimension_code": "EC", "level": "MUST_SECRET", "source_subgraph": "GRAPH_SECRET", "scoring_note": "AUX_SECRET"}], "report", "EC", include_aux=False)
        for hidden in ("MUST_SECRET", "GRAPH_SECRET", "AUX_SECRET"):
            self.assertNotIn(hidden, text)

    def test_offline_verdicts_bind_report_and_rubric(self):
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            rubric_path = Path(folder) / "rubrics.json"
            report_path = Path(folder) / "report.md"
            item = {"id": "a", "dimension_code": "EC", "criterion": "criterion", "level": "must", "polarity": "positive"}
            rubric_path.write_text(json.dumps([item]), encoding="utf-8")
            report_path.write_text("report", encoding="utf-8")
            task = {"model": "m", "subject": "biology", "query_id": "q", "mode": "RR", "rubrics_path": str(rubric_path), "report_path": str(report_path)}
            fingerprint = judge.request_hash(model=config.judge_model("gemini"), base_url=config.load_env()[0], params=config.JUDGE_PARAMS["gemini"], system=judge.system_for_policy(), prompt=judge.build_dim_prompt([item], "report", "EC", include_aux=False, strip_wrapper_metadata=True))
            meta = {**task, "judge": "gemini", "rep": 0, "judge_model": config.judge_model("gemini"), "request_hash": fingerprint, "report_hash": hashlib.sha256(b"report").hexdigest()}
            record = judge._record(meta, item, passed=True, success=True)
            self.assertEqual(task_result(task, [record])["report_score"], 1.0)
            for key, value in [("criterion", "old criterion"), ("judge_policy", "different-policy"), ("rubric_hash", "old"), ("report_hash", "old"), ("judge_model", "old-model"), ("query_id", "other"), ("request_hash", "invented-hash")]:
                with self.subTest(key=key), self.assertRaises(ValueError):
                    task_result(task, [{**record, key: value}])
            with patch.object(config, "load_env", return_value=("https://changed.example/v1", None)), self.assertRaises(ValueError):
                task_result(task, [record])
            with patch.dict(config.JUDGE_PARAMS, {"gemini": {"temperature": 0.9}}), self.assertRaises(ValueError):
                task_result(task, [record])
            report_path.write_text("changed report", encoding="utf-8")
            with self.assertRaises(ValueError):
                task_result(task, [record])

    def test_cache_paths_cannot_escape_or_collide_by_delimiter(self):
        root = Path(tempfile.gettempdir()) / "judge-cache-test"
        path = judge.cache_path(root, "../../judge", "../../../../escaped", "../q", 0, "../r", 0)
        self.assertTrue(path.resolve().is_relative_to(root.resolve()))
        self.assertNotEqual(judge.cache_path(root, "gemini", "a_b", "c", 0, "r", 0),
                            judge.cache_path(root, "gemini", "a", "b_c", 0, "r", 0))


class JudgeCacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_openai_compatible_judge_requires_its_own_endpoint(self):
        with (
            patch.object(config, "load_env", return_value=(None, "offline-placeholder")),
            patch.object(config, "judge_model", return_value="openai/example"),
            self.assertRaisesRegex(ValueError, "JUDGE_BASE_URL"),
        ):
            await evaluate([], Namespace(concurrency=1))

    async def test_dimension_cache_and_failed_api_record(self):
        item = {"id": "a", "dimension_code": "EC", "criterion": "criterion", "level": "must", "polarity": "positive"}
        meta = {"subject": "biology", "model": "m", "query_id": "q", "judge": "gemini", "rep": 0}
        calls = []

        async def completion(*args, **kwargs):
            calls.append(1)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"verdicts":[{"id":"a","pass":true,"reason":"supported"}]}'))], usage={})

        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, {"litellm": SimpleNamespace()}), patch.object(judge, "_call_litellm", completion):
            kwargs: dict[str, Any] = {
                "judge": "gemini", "unit_meta": meta, "report_text": "report", "items": [(0, item)],
                "dimension": "EC", "rep": 0, "sem": asyncio.Semaphore(1), "result_dir": Path(folder),
                "base_url": None, "api_key": "offline-placeholder", "timeout": 1, "max_attempts": 1,
            }
            first = await judge.evaluate_one_dimension(**kwargs)
            second = await judge.evaluate_one_dimension(**kwargs)
            self.assertTrue(first[0][1])
            self.assertFalse(second[0][1])
            self.assertEqual(len(calls), 1)
            self.assertEqual(report_score([first[0][0]]), 1.0)
            with patch.object(config, "judge_model", return_value="openai/other-judge"):
                changed = await judge.evaluate_one_dimension(**kwargs)
            self.assertTrue(changed[0][1])
            self.assertEqual(len(calls), 2)
            changed_report = await judge.evaluate_one_dimension(**(kwargs | {"report_text": "changed report"}))
            self.assertTrue(changed_report[0][1])
            self.assertEqual(len(calls), 3)
            with patch.object(judge, "_call_litellm", side_effect=RuntimeError("offline API failure")):
                failed = await judge.evaluate_one_dimension(**(kwargs | {"report_text": "uncached report"}))
            self.assertIs(failed[0][0]["success"], False)
            with self.assertRaises(ValueError):
                report_score([failed[0][0]])


if __name__ == "__main__":
    unittest.main()
