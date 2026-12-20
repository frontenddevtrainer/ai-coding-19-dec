from __future__ import annotations

import threading
from collections.abc import Callable

from talentmatch.workers.runner import run_worker


def test_worker_logs_its_start_and_stop_and_returns_when_told_to_stop(
    log_lines: Callable[[], list[dict[str, object]]],
) -> None:
    stop = threading.Event()
    stop.set()

    run_worker(stop)

    assert [line["event"] for line in log_lines()] == [
        "worker_started",
        "worker_stopped",
    ]
