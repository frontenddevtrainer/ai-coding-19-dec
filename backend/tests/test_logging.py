from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping
from types import TracebackType

import pytest

from talentmatch.core.correlation import correlation_scope
from talentmatch.core.structured_logging import (
    PERSONAL_FIELD_NAMES,
    REDACTED,
    JsonFormatter,
    log_event,
)

SYNTHETIC_CV_TEXT = "SYNTHETIC-CV-TEXT staff nurse 2019"


ExcInfo = tuple[type[BaseException], BaseException, TracebackType | None]


def format_event(
    event: str, fields: Mapping[str, object] | None = None
) -> dict[str, object]:
    record = logging.LogRecord(
        name="talentmatch.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=event,
        args=None,
        exc_info=None,
    )
    record.fields = fields or {}
    entry: dict[str, object] = json.loads(JsonFormatter().format(record))
    return entry


def fail_to_parse() -> None:
    raise ValueError(SYNTHETIC_CV_TEXT)


def capture_exception_info() -> ExcInfo:
    try:
        fail_to_parse()
    except ValueError as err:
        return (type(err), err, err.__traceback__)
    raise AssertionError("fail_to_parse did not raise")


def test_event_is_one_json_object_with_fields() -> None:
    entry = format_event("run_started", {"run_id": "run-1", "candidates": 200})

    assert entry["event"] == "run_started"
    assert entry["level"] == "INFO"
    assert entry["run_id"] == "run-1"
    assert entry["candidates"] == 200


def test_event_inside_a_scope_carries_the_correlation_id() -> None:
    with correlation_scope("log-correlation-1234"):
        entry = format_event("run_started")

    assert entry["correlation_id"] == "log-correlation-1234"


def test_event_outside_a_scope_has_no_correlation_id() -> None:
    assert "correlation_id" not in format_event("run_started")


def test_a_field_cannot_replace_the_event_name() -> None:
    entry = format_event("run_started", {"event": "other", "level": "FATAL"})

    assert entry["event"] == "run_started"
    assert entry["level"] == "INFO"


@pytest.mark.parametrize("field_name", sorted(PERSONAL_FIELD_NAMES))
def test_cv_text_and_identity_fields_are_redacted(field_name: str) -> None:
    entry = format_event("candidate_parsed", {field_name: SYNTHETIC_CV_TEXT})

    assert entry[field_name] == REDACTED
    assert SYNTHETIC_CV_TEXT not in json.dumps(entry)


def test_personal_fields_are_redacted_inside_nested_data() -> None:
    entry = format_event(
        "candidate_parsed",
        {
            "profile": {
                "roles": [{"cv_text": SYNTHETIC_CV_TEXT}],
                "email": SYNTHETIC_CV_TEXT,
            }
        },
    )

    assert SYNTHETIC_CV_TEXT not in json.dumps(entry)


def test_field_names_are_matched_without_regard_to_case() -> None:
    entry = format_event("candidate_parsed", {"Email": SYNTHETIC_CV_TEXT})

    assert SYNTHETIC_CV_TEXT not in json.dumps(entry)


def test_exception_log_has_the_type_but_not_the_message() -> None:
    record = logging.LogRecord(
        "talentmatch.test",
        logging.ERROR,
        __file__,
        1,
        "parse_failed",
        None,
        exc_info=capture_exception_info(),
    )

    entry = json.loads(JsonFormatter().format(record))

    assert entry["exception_type"] == "ValueError"
    assert SYNTHETIC_CV_TEXT not in json.dumps(entry)


def test_log_event_helper_writes_the_fields(
    log_lines: Callable[[], list[dict[str, object]]],
) -> None:
    log_event(
        logging.getLogger("talentmatch.test"),
        logging.INFO,
        "vacancy_created",
        vacancy_id="v-1",
    )

    assert log_lines()[-1]["vacancy_id"] == "v-1"
