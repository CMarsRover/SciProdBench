from types import SimpleNamespace

import pytest

from web_app.core.task_executor import _session_result


@pytest.mark.parametrize("answer", ["", "partial output"])
def test_failed_run_preserves_api_error(answer):
    error = "QUOTA_EXHAUSTED[model]: 402 Payment required"
    result = _session_result(SimpleNamespace(
        status="failed", error_message=error, model_boxed_answer=answer, model_response=None,
    ))
    assert result["status"] == "failed"
    assert result["error_message"] == error


@pytest.mark.parametrize("answer,summary", [("", "summary"), ("answer", ""), (" ", "")])
def test_completion_requires_output(answer, summary):
    result = _session_result(SimpleNamespace(
        status="completed", error_message=None, model_boxed_answer=answer,
        model_response={"summary": summary},
    ))
    if answer.strip() or summary:
        assert result["status"] == "completed"
        assert result["final_answer"] == (answer or summary)
        assert result["error_message"] is None
    else:
        assert result["status"] == "failed"
        assert result["error_message"]
