"""The criterion uses the values of the plans and cannot change."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from uuid import UUID

import pytest

from talentmatch.domain.criterion import Criterion, CriterionCategory, CriterionKind


@pytest.mark.parametrize(
    ("kind", "category"),
    [
        ("essential", "registration"),
        ("essential", "experience"),
        ("essential", "skills"),
        ("desirable", "qualification"),
        ("desirable", "knowledge"),
        ("desirable", "values"),
        ("desirable", "other"),
    ],
)
def test_person_spec_values_are_accepted(kind: str, category: str) -> None:
    assert CriterionKind(kind) == kind
    assert CriterionCategory(category) == category


def test_criterion_cannot_be_changed() -> None:
    criterion = Criterion(
        id=UUID(int=1),
        kind=CriterionKind.ESSENTIAL,
        category=CriterionCategory.REGISTRATION,
        statement="Current NMC registration (Adult)",
        weight=1.0,
        is_knockout=True,
    )

    with pytest.raises(FrozenInstanceError):
        criterion.weight = 2.0  # type: ignore[misc]  # the test needs the bad write
