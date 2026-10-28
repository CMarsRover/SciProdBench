from __future__ import annotations

from types import SimpleNamespace

from eulerflow.billing.tracker import billing_numbers, format_billing_summary


def _client() -> SimpleNamespace:
    return SimpleNamespace(
        total_tokens={
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "cached_tokens": 2,
        },
        billing_price_input=1.0,
        billing_price_cached_input=0.5,
        billing_price_output=2.0,
        model_name="test-model",
    )


def test_billing_numbers_preserves_legacy_calls_and_adds_layered_stats() -> None:
    legacy = {"browsecomp-plus-search::search": 19}
    stats = {
        "attempted": {"browsecomp-plus-search::search": 19},
        "arguments_valid": {"browsecomp-plus-search::search": 16},
        "dispatched": {"browsecomp-plus-search::search": 16},
        "succeeded": {"browsecomp-plus-search::search": 16},
    }

    result = billing_numbers(_client(), legacy, tool_call_stats=stats)

    assert result["tool_calls"] == legacy
    assert result["tool_call_stats"] == stats


def test_billing_numbers_omits_layered_stats_for_legacy_callers() -> None:
    result = billing_numbers(_client(), {"server::tool": 1})

    assert result["tool_calls"] == {"server::tool": 1}
    assert "tool_call_stats" not in result


def test_text_summary_labels_attempted_and_dispatched_counts() -> None:
    tool_key = "browsecomp-plus-search::search"
    stats = {
        "attempted": {tool_key: 19},
        "arguments_valid": {tool_key: 16},
        "dispatched": {tool_key: 16},
        "succeeded": {tool_key: 15},
    }

    summary = format_billing_summary(_client(), {tool_key: 19}, tool_call_stats=stats)

    assert "尝试: 19" in summary
    assert "参数有效: 16" in summary
    assert "已分派: 16" in summary
    assert "成功: 15" in summary
    assert f"{tool_key:<42}  19 次" not in summary
