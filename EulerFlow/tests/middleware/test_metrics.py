from __future__ import annotations

from types import SimpleNamespace

import pytest
from omegaconf import OmegaConf

from eulerflow.middleware.metrics import (
    EXTERNAL_TOOL_CALL_PREDICATE_SESSION_KEY,
    LLM_CLIENT_SESSION_KEY,
    TOOL_CALL_STATS_SINK_SESSION_KEY,
    MetricsMiddleware,
)


def _call(call_id: str, server: str = "browse") -> dict:
    return {
        "server_name": server,
        "tool_name": "search",
        "arguments": {"query": "safe"},
        "id": call_id,
    }


def _bad(call_id: str) -> dict:
    return {
        "error_code": "ARGUMENTS_JSON_INVALID",
        "server_name": "browse",
        "tool_name": "search",
        "id": call_id,
    }


@pytest.mark.asyncio
async def test_metrics_owns_four_layer_counts_and_updates_compatibility_sink():
    middleware = MetricsMiddleware(OmegaConf.create({}))
    sink_events: list[tuple[str, str, int]] = []
    session = {
        TOOL_CALL_STATS_SINK_SESSION_KEY: (
            lambda stage, key, count=1: sink_events.append((stage, key, count))
        ),
        EXTERNAL_TOOL_CALL_PREDICATE_SESSION_KEY: (
            lambda call: call.get("server_name") != "worker"
        ),
    }
    valid = [_call("one"), _call("worker", "worker"), _call("two")]

    await middleware.after_parse(None, valid, [_bad("bad")], "ignored", session)
    await middleware.after_tool_dispatch_batch(
        valid,
        [
            ("one", {"result": "ok"}),
            ("worker", {"error": "failed"}),
        ],
        session,
    )

    state = middleware._state(session)
    assert {
        stage: dict(counts) for stage, counts in state["tool_call_stats"].items()
    } == {
        "attempted": {"browse::search": 3},
        "arguments_valid": {"browse::search": 2},
        "dispatched": {"browse::search": 1},
        "succeeded": {"browse::search": 1},
    }
    assert dict(state["tool_calls"]) == {"browse::search": 3}
    assert sink_events == [
        ("attempted", "browse::search", 1),
        ("attempted", "browse::search", 1),
        ("attempted", "browse::search", 1),
        ("arguments_valid", "browse::search", 1),
        ("arguments_valid", "browse::search", 1),
        ("dispatched", "browse::search", 1),
        ("succeeded", "browse::search", 1),
    ]
    assert state["tool_calls_per_turn"] == [1]


@pytest.mark.asyncio
async def test_run_end_passes_layered_counts_to_billing_formatter(monkeypatch):
    middleware = MetricsMiddleware(OmegaConf.create({}))
    client = SimpleNamespace(billing_enabled=True)
    session = {LLM_CLIENT_SESSION_KEY: client}
    captured: dict = {}

    def fake_formatter(llm_client, tool_calls, *, tool_call_stats=None):
        captured.update(
            llm_client=llm_client,
            tool_calls=tool_calls,
            tool_call_stats=tool_call_stats,
        )
        return "summary"

    monkeypatch.setattr(
        "eulerflow.billing.tracker.format_billing_summary", fake_formatter
    )
    monkeypatch.setattr(
        "builtins.print", lambda value: captured.setdefault("print", value)
    )

    await middleware.on_run_start({}, session)
    await middleware.after_parse(None, [_call("one")], [], "", session)
    await middleware.after_tool_dispatch_batch(
        [_call("one")], [("one", {"error": "backend"})], session
    )
    await middleware.on_run_end(False, False, session)

    assert captured["llm_client"] is client
    assert captured["tool_calls"] == {"browse::search": 1}
    assert captured["tool_call_stats"] == {
        "attempted": {"browse::search": 1},
        "arguments_valid": {"browse::search": 1},
        "dispatched": {"browse::search": 1},
        "succeeded": {},
    }
    assert captured["print"] == "summary"
