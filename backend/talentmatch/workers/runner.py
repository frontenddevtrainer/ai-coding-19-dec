"""Worker process loop.

The queue consumers come with the story "Run the shortlist pipeline on the queue".
Until then the worker starts, validates its configuration and waits for a stop signal.
This lets the platform deploy and monitor the worker container now.
"""

from __future__ import annotations

import logging
import signal
import threading

from talentmatch.core.settings import load_config
from talentmatch.core.structured_logging import configure_logging, log_event

__all__ = ["main", "run_worker"]

logger = logging.getLogger("talentmatch.workers")


def run_worker(stop: threading.Event) -> None:
    """Block until `stop` is set. Log the start and the end."""
    log_event(logger, logging.INFO, "worker_started")
    stop.wait()
    log_event(logger, logging.INFO, "worker_stopped")


def main() -> int:
    """Entry point: `python -m talentmatch.workers`."""
    config = load_config()
    configure_logging(config.settings.log_level)

    stop = threading.Event()
    for signal_number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signal_number, lambda _signum, _frame: stop.set())
    run_worker(stop)
    return 0
