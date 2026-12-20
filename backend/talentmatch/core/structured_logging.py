"""Structured JSON logs (U-07).

Rules for callers:
- The log message is a fixed event name, for example `run_started`.
- Put the data in keyword fields: `log_event(logger, INFO, "run_started", run_id=...)`.
- Never put a CV, a name or contact details in the message or in a field.
  The formatter removes known personal field names as a second safety net.
"""

from __future__ import annotations

import json
import logging
import sys
import traceback
from collections.abc import Mapping
from datetime import UTC, datetime

from talentmatch.core.correlation import current_correlation_id
from talentmatch.core.settings import LogLevel

__all__ = [
    "PERSONAL_FIELD_NAMES",
    "REDACTED",
    "JsonFormatter",
    "configure_logging",
    "log_event",
]

REDACTED = "[redacted]"

PERSONAL_FIELD_NAMES = frozenset(
    {
        "cv",
        "cv_text",
        "resume",
        "name",
        "full_name",
        "first_name",
        "last_name",
        "display_name",
        "email",
        "email_address",
        "phone",
        "phone_number",
        "address",
        "postcode",
        "date_of_birth",
        "dob",
        "nationality",
        "marital_status",
        "gender",
        "photo",
    }
)


def log_event(logger: logging.Logger, level: int, event: str, **fields: object) -> None:
    """Write one structured event."""
    logger.log(level, event, extra={"fields": fields})


class JsonFormatter(logging.Formatter):
    """Format each record as one JSON object on one line."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {}
        fields = getattr(record, "fields", None)
        if isinstance(fields, Mapping):
            entry.update(_scrub_mapping(fields))

        entry["timestamp"] = datetime.fromtimestamp(record.created, tz=UTC).isoformat(
            timespec="milliseconds"
        )
        entry["level"] = record.levelname
        entry["logger"] = record.name
        entry["event"] = record.getMessage()

        correlation_id = current_correlation_id()
        if correlation_id is not None:
            entry["correlation_id"] = correlation_id

        if isinstance(record.exc_info, tuple) and record.exc_info[0] is not None:
            # Message nahi likhte, usme data aa sakta hai. Type aur stack kaafi hain.
            entry["exception_type"] = record.exc_info[0].__name__
            entry["traceback"] = "".join(traceback.format_tb(record.exc_info[2]))

        return json.dumps(entry, default=str, ensure_ascii=False)


def _scrub_mapping(fields: Mapping[object, object]) -> dict[str, object]:
    return {
        str(key): REDACTED
        if str(key).lower() in PERSONAL_FIELD_NAMES
        else _scrub_value(item)
        for key, item in fields.items()
    }


def _scrub_value(value: object) -> object:
    if isinstance(value, Mapping):
        return _scrub_mapping(value)
    if isinstance(value, list | tuple):
        return [_scrub_value(item) for item in value]
    return value


def configure_logging(level: LogLevel) -> None:
    """Send all logs to stdout as JSON. Call this one time, at startup.

    Container Apps collects stdout and sends it to Log Analytics.
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # Uvicorn apne handlers lagata hai. Unhe hatao taaki sab logs JSON mein jaayein.
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True

    # Azure SDK INFO level par har HTTP call log karta hai.
    logging.getLogger("azure").setLevel(logging.WARNING)
