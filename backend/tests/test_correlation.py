from __future__ import annotations

import pytest

from talentmatch.core.correlation import (
    CORRELATION_HEADER,
    accept_correlation_id,
    correlation_scope,
    current_correlation_id,
    propagation_headers,
)


def test_scope_makes_an_id_and_removes_it_at_the_end() -> None:
    with correlation_scope() as correlation_id:
        assert current_correlation_id() == correlation_id

    assert current_correlation_id() is None


def test_scope_uses_the_id_that_a_queue_message_carries() -> None:
    with correlation_scope("job-correlation-1234") as correlation_id:
        assert correlation_id == "job-correlation-1234"


def test_inner_scope_restores_the_outer_id() -> None:
    with correlation_scope("outer-correlation-1") as outer:
        with correlation_scope("inner-correlation-2"):
            pass

        assert current_correlation_id() == outer


@pytest.mark.parametrize(
    "unsafe",
    [
        "",
        "short",
        "has spaces in it",
        "a" * 65,
        "line\nbreak-in-id-1234",
        '{"x":1}-12345',
    ],
)
def test_unsafe_incoming_id_is_not_accepted(unsafe: str) -> None:
    assert accept_correlation_id(unsafe) is None


def test_scope_replaces_an_unsafe_id_with_a_new_one() -> None:
    with correlation_scope("bad id!") as correlation_id:
        assert correlation_id != "bad id!"
        assert accept_correlation_id(correlation_id) == correlation_id


def test_propagation_headers_carry_the_current_id() -> None:
    with correlation_scope("outgoing-correlation-1") as correlation_id:
        assert propagation_headers() == {CORRELATION_HEADER: correlation_id}


def test_propagation_headers_are_empty_outside_a_scope() -> None:
    assert propagation_headers() == {}
