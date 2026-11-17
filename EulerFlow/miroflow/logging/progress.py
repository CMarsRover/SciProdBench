# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""One-line progress events of the orchestration framework.

Printed to stdout with a fixed ``[EF hh:mm:ss]`` prefix (and mirrored to the
task tracer) so a run can be followed live: which phase the coordinator is in,
which worker was dispatched for which plan item, what the file check and the
independent review concluded, and when a worker is sent back to fix something.
``grep '^\\[EF '`` on a run's stdout gives the whole story without model output.
"""

from __future__ import annotations

import time


def progress(message: str, level: str = "INFO") -> None:
    print(f"[EF {time.strftime('%H:%M:%S')}] {message}", flush=True)
    try:
        from miroflow.logging.task_tracer import get_tracer

        get_tracer().log(f"EF: {message}", level=level)
    except Exception:  # noqa: BLE001 — progress output must never break a run
        pass
