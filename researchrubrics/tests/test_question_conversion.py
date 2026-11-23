import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from researchrubrics_harness.tools.convert_questions import build_bundles, write_bundles
from researchrubrics_harness.harnessruntime import load_task_bundle_pair


class QuestionConversionTests(unittest.TestCase):
    def setUp(self):
        self.question = {
            "question_id": "q_example", "text": "Compare the scientific mechanisms.",
            "source_subgraph": {"nodes": {"eu_1": {"dimension": "problem", "text": "Visible evidence."}}},
        }

    def test_agent_result_round_trips_into_task_loader(self):
        bundles = build_bundles({"paper_id": "example-paper", "final_questions": [self.question]})
        self.assertEqual(len(bundles), 1)
        self.assertEqual(bundles[0]["paper_key"], "example-paper")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_bundles(bundles, root, "questions.json")
            stem = bundles[0]["file_stem"]
            task = load_task_bundle_pair(root / "query_rubrics" / f"{stem}.json", root / "citation" / f"{stem}.json")
            self.assertEqual(task.query, self.question["text"])

    def test_direct_question_list_and_wrapped_record_keep_evidence(self):
        for data in ([self.question], [{"question": self.question, "source_question": "paper.json (q_example)"}]):
            bundle = build_bundles(data)[0]
            record = bundle["query_rubrics"]["records"][0]
            self.assertEqual(record["query"], self.question["text"])
            self.assertEqual(record["source_subgraph"], self.question["source_subgraph"])

    def test_empty_or_invalid_input_fails(self):
        for data in ([], {"final_questions": []}, [{"question_id": "q", "text": ""}], [None]):
            with self.subTest(data=data), self.assertRaises(ValueError):
                build_bundles(data)

    def test_empty_conversion_cli_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "questions.json"
            source.write_text(json.dumps({"paper_id": "paper", "final_questions": []}), encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "tools" / "convert_questions.py"
            result = subprocess.run([sys.executable, "-B", str(script), "--input", str(source), "--out-dir", str(root / "tasks")], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / "tasks").exists())


if __name__ == "__main__":
    unittest.main()
