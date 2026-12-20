"""One criterion of a person specification (plans/01 section 6)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

__all__ = ["Criterion", "CriterionCategory", "CriterionKind"]


class CriterionKind(StrEnum):
    """Says if a candidate must meet the criterion or if it is an advantage."""

    ESSENTIAL = "essential"
    DESIRABLE = "desirable"


class CriterionCategory(StrEnum):
    """The subject of a criterion (plans/03 step 1)."""

    REGISTRATION = "registration"
    QUALIFICATION = "qualification"
    EXPERIENCE = "experience"
    SKILLS = "skills"
    KNOWLEDGE = "knowledge"
    VALUES = "values"
    OTHER = "other"


@dataclass(frozen=True, slots=True, kw_only=True)
class Criterion:
    """One requirement that the system assesses for each candidate.

    A knockout criterion that is not evidenced limits the band of the match. It
    does not reject the candidate.
    """

    id: UUID
    kind: CriterionKind
    category: CriterionCategory
    statement: str
    weight: float
    is_knockout: bool
