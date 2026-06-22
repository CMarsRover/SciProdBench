# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Stream output byte guardrails (problem #1's surviving part, §6, D8).

Orthogonal to the directory layout: even with bind-mounted artifacts, a runaway
``print`` loop or a giant base64 image can blow up kernel memory / the exec log.
Two pure, injectable helpers:

- ``ByteBudget`` — bound accumulation *at the append site* (§6.1) so we never
  buffer the full firehose before truncating.
- ``bound_outputs`` — sanitise a jupyter ``raw_outputs`` list before it is
  persisted (§6.2): cap total bytes and replace oversized base64 ``image/png``
  with a reference marker (the replay re-reads the file from artifacts/, so the
  inline base64 was double storage anyway).
"""

from __future__ import annotations

import os
from typing import Any, Dict, List

DEFAULT_STREAM_BUDGET = 256 * 1024  # §6.1 per-exec kernel accumulation cap
DEFAULT_RECORD_BUDGET = 256 * 1024  # §6.2 per-record outputs byte cap
DEFAULT_IMAGE_INLINE_MAX = 64 * 1024  # base64 image/png above this → reference


def stream_byte_budget() -> int:
    """Per-exec stdout/stderr accumulation cap (env ``SANDBOX_STREAM_MAX_BYTES``)."""
    raw = os.environ.get("SANDBOX_STREAM_MAX_BYTES", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return DEFAULT_STREAM_BUDGET


class ByteBudget:
    """Append-site accumulation guard.

    Feed each chunk through :meth:`take`; it returns the (possibly truncated or
    empty) slice that fits within the remaining budget and flips ``truncated``
    once the limit is hit. Encodes utf-8 to measure real bytes.
    """

    def __init__(self, limit: int = DEFAULT_STREAM_BUDGET) -> None:
        self.limit = max(0, int(limit))
        self.used = 0
        self.truncated = False

    def take(self, text: str) -> str:
        if not text:
            return ""
        if self.used >= self.limit:
            self.truncated = True
            return ""
        encoded = text.encode("utf-8", "replace")
        remaining = self.limit - self.used
        if len(encoded) <= remaining:
            self.used += len(encoded)
            return text
        # Truncate on a safe utf-8 boundary within the remaining budget.
        clipped = encoded[:remaining].decode("utf-8", "ignore")
        self.used += len(clipped.encode("utf-8", "replace"))
        self.truncated = True
        return clipped


def bound_outputs(
    raw_outputs: List[Dict[str, Any]],
    *,
    record_budget: int = DEFAULT_RECORD_BUDGET,
    image_inline_max: int = DEFAULT_IMAGE_INLINE_MAX,
) -> List[Dict[str, Any]]:
    """Return a persistence-safe copy of ``raw_outputs``.

    - Oversized base64 ``image/png`` payloads are replaced with
      ``{"image/png__ref": {"bytes": N, "elided": True}}`` (file lives in
      artifacts/; inline base64 was double storage).
    - Once the cumulative text byte total exceeds ``record_budget`` the rest is
      dropped and a ``{"type": "truncated"}`` marker appended.
    """
    out: List[Dict[str, Any]] = []
    total = 0
    for item in raw_outputs or []:
        if total >= record_budget:
            out.append({"type": "truncated", "reason": "record_budget_exceeded"})
            break
        new_item = dict(item)
        data = new_item.get("data")
        if isinstance(data, dict):
            data = dict(data)
            img = data.get("image/png")
            if isinstance(img, str) and len(img) > image_inline_max:
                data.pop("image/png", None)
                data["image/png__ref"] = {"bytes": len(img), "elided": True}
            new_item["data"] = data
        # Measure the text-ish payload for the running total.
        text = new_item.get("text")
        if isinstance(text, str):
            total += len(text.encode("utf-8", "replace"))
        elif isinstance(new_item.get("data"), dict):
            tp = new_item["data"].get("text/plain")
            if isinstance(tp, str):
                total += len(tp.encode("utf-8", "replace"))
        out.append(new_item)
    return out
