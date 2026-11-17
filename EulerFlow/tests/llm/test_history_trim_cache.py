# SPDX-FileCopyrightText: 2026 SciProdBench
#
# SPDX-License-Identifier: Apache-2.0

"""History trimming must leave the request prefix cacheable.

A prompt cache matches a request against the previous one from the start; the
part up to the previous request's cache breakpoint is reused only if it is
unchanged. These tests replay a long native-protocol worker conversation through
the real Claude client and measure how much of each request is such a prefix.
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace as NS

from omegaconf import OmegaConf

from miroflow.llm.claude_anthropic import ClaudeAnthropicClient
from miroflow.llm.tool_protocol import tool_results_message

TOOL_DEFS = [{"name": "sandbox", "tools": [{"name": "run", "description": "d", "schema": {}}]}]
TURNS = 50
OMITTED = "Tool result is omitted to save tokens."


def _client(keep: int, batch: int, requests: list):
    def create(*, messages, **_):
        requests.append(messages)
        return NS(content=[NS(type="text", text="ok")], usage=None, stop_reason="end_turn")

    client = ClaudeAnthropicClient.__new__(ClaudeAnthropicClient)
    client.cfg = OmegaConf.create({"tool_protocol": "native"})
    client.tool_definitions = TOOL_DEFS
    client.async_client = False
    client.model_name, client.temperature, client.max_tokens = "m", 1.0, 100
    client.top_p, client.top_k = 1.0, -1
    client.keep_tool_result_batch = batch
    client.last_call_tokens = {}
    client.total_tokens = {"prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0}
    client.client = NS(messages=NS(create=create))
    client._keep = keep
    return client


def _replay(keep: int, batch: int) -> list[list[dict]]:
    """The requests of a worker that makes one tool call per turn."""
    requests: list = []
    client = _client(keep, batch, requests)
    history = [{"role": "user", "content": [{"type": "text", "text": "the subtask"}]}]
    for turn in range(TURNS):
        asyncio.run(client._create_message.__wrapped__(client, "SYSTEM", history, TOOL_DEFS, keep_tool_result=keep))
        call_id = f"call_{turn}"
        history.append(
            {"role": "assistant", "content": [{"type": "tool_use", "id": call_id, "name": "sandbox__run", "input": {"n": turn}}]}
        )
        history.append(tool_results_message([(call_id, {"text": f"result {turn} " + "x" * 200})]))
    return requests


def _strip(messages):
    return [
        {**m, "content": [{k: v for k, v in b.items() if k != "cache_control"} for b in m["content"]]}
        if isinstance(m["content"], list)
        else m
        for m in messages
    ]


def _reused(requests) -> list[float]:
    """Per request: the share of it that is the previous request, unchanged, up to its breakpoint."""
    shares = []
    for prev, cur in zip(requests, requests[1:]):
        prev, cur = _strip(prev), _strip(cur)
        hit = cur[: len(prev)] == prev  # the previous breakpoint sits on its last message
        shares.append(len(json.dumps(prev)) / len(json.dumps(cur)) if hit else 0.0)
    return shares


def test_native_tool_result_turn_gets_a_cache_breakpoint():
    requests = _replay(keep=-1, batch=1)
    for messages in requests[1:]:
        last = messages[-1]["content"][-1]
        assert last["type"] == "tool_result" and last.get("cache_control") == {"type": "ephemeral"}
    assert sum(b.get("cache_control") is not None for m in requests[-1] for b in m["content"]) == 1


def test_one_per_turn_trimming_breaks_the_prefix_every_turn():
    shares = _reused(_replay(keep=15, batch=1))
    assert all(s > 0.0 for s in shares[:14])
    assert all(s == 0.0 for s in shares[15:]), "the behaviour batch trimming replaces"


def test_batch_trimming_keeps_the_prefix_between_cut_offs():
    requests = _replay(keep=15, batch=15)
    shares = _reused(requests)
    misses = [i for i, s in enumerate(shares) if s == 0.0]
    assert len(misses) <= TURNS // 15, f"prefix rewritten on requests {misses}"
    assert all(s > 0.8 for i, s in enumerate(shares) if i >= 5 and i not in misses)
    # The window holds 15..29 results and never grows past that.
    for messages in requests:
        kept = sum(
            b.get("type") == "tool_result" and b.get("content") != OMITTED for m in messages for b in m["content"]
        )
        assert kept <= 29
    assert any(
        b.get("content") == OMITTED for m in requests[-1] for b in m["content"] if b.get("type") == "tool_result"
    )


def test_batch_of_one_is_the_old_trimming():
    client = ClaudeAnthropicClient.__new__(ClaudeAnthropicClient)
    history = [{"role": "user", "content": "task"}]
    for i in range(20):
        history += [{"role": "assistant", "content": f"a{i}"}, {"role": "user", "content": f"r{i}"}]
    for batch in (None, 1):
        if batch is not None:
            client.keep_tool_result_batch = batch
        kept = [m["content"] for m in client._remove_tool_result_from_messages(history, 15) if m["role"] == "user"]
        assert kept == ["task"] + [OMITTED] * 5 + [f"r{i}" for i in range(5, 20)]
