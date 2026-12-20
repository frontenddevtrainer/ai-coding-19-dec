"""Database migration entry point: `python -m talentmatch.migrate`.

The deploy pipeline runs this command in a Container Apps job before it starts a new
API version. The schema story ("Make the core database schema and migrations") adds
the real migrations here. Until then there is nothing to apply.
"""

from __future__ import annotations

import logging

from talentmatch.core.settings import load_config
from talentmatch.core.structured_logging import configure_logging, log_event

__all__ = ["main"]

logger = logging.getLogger("talentmatch.migrate")


def main() -> int:
    config = load_config()
    configure_logging(config.settings.log_level)
    log_event(logger, logging.INFO, "migrations_none_defined")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
