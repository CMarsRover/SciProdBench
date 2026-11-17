# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for quota/balance exhaustion detection (is_quota_error) and the
QuotaExhaustedError exception used to stop a batch on dead quota.
"""

from __future__ import annotations

import pytest

from miroflow.llm.base import QuotaExhaustedError, is_quota_error


@pytest.mark.parametrize(
    "text",
    [
        "Error code: 429 - insufficient_quota",
        "You exceeded your current quota, please check your plan",
        '{"name": "InsufficientBalanceError"}',
        "Insufficient balance",
        "Not enough credits to complete this request",
        "Payment Required",
        "账户欠费，请充值",
        "余额不足",
    ],
)
def test_quota_markers_match(text):
    assert is_quota_error(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        "200 OK",
        "Connection reset by peer",
        "rate limit exceeded, please slow down",  # transient, not exhausted
        "401 Unauthorized: invalid api key",       # auth != no money
        "Input is too long for requested model",   # context limit, handled elsewhere
    ],
)
def test_non_quota_text_does_not_match(text):
    assert is_quota_error(text) is False


def test_401_is_not_quota():
    # An auth failure must NOT stop the batch — it should fail normally so the
    # user fixes the key, not think they're out of money.
    assert is_quota_error("HTTP 401 invalid_api_key") is False


def test_env_override_replaces_default_markers(monkeypatch):
    monkeypatch.setenv("QUOTA_ERROR_MARKERS", "my-custom-marker,another")
    # default markers no longer apply once overridden
    assert is_quota_error("Insufficient balance") is False
    assert is_quota_error("hit MY-CUSTOM-MARKER here") is True
    assert is_quota_error("ANOTHER one") is True


def test_env_override_empty_falls_back_to_defaults(monkeypatch):
    monkeypatch.setenv("QUOTA_ERROR_MARKERS", "   ")
    assert is_quota_error("Insufficient balance") is True


def test_quota_exhausted_error_carries_source():
    err = QuotaExhaustedError("serper", "not enough credits")
    assert err.source == "serper"
    assert "serper" in str(err)
    assert "not enough credits" in str(err)


def test_quota_exhausted_error_is_exception():
    assert issubclass(QuotaExhaustedError, Exception)
