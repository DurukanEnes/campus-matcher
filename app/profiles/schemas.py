"""Profile API contract (WBS-3.1, FR-05, FR-34)."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_INTERESTS = 10
MAX_INTEREST_LENGTH = 30

DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)]
Interest = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_INTEREST_LENGTH)
]


def _unique(values: list[str]) -> list[str]:
    """Keeps the first spelling of each value, ignoring case."""
    seen: set[str] = set()
    result = []
    for value in values:
        if value.casefold() not in seen:
            seen.add(value.casefold())
            result.append(value)
    return result


class ActivityPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Category names as GET /venues uses them, e.g. "Library", "Gym".
    categories: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]] = Field(
        default_factory=list, max_length=20
    )

    @field_validator("categories")
    @classmethod
    def _dedupe(cls, value: list[str]) -> list[str]:
        return _unique(value)


class ProfileUpdate(BaseModel):
    """PATCH body: only the fields that are sent change. faculty and
    department can be cleared with null or ""; display_name cannot (UC-03 A1)."""

    model_config = ConfigDict(extra="forbid")

    display_name: DisplayName | None = None
    faculty: OptionalText | None = None
    department: OptionalText | None = None
    interests: list[Interest] | None = Field(default=None, max_length=MAX_INTERESTS)
    activity_preferences: ActivityPreferences | None = None

    @field_validator("display_name", "interests", "activity_preferences", mode="before")
    @classmethod
    def _not_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("faculty", "department")
    @classmethod
    def _empty_is_none(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("interests")
    @classmethod
    def _dedupe(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _unique(value)


class PublicProfileOut(BaseModel):
    """What other members see; no e-mail address."""

    user_id: int
    display_name: str | None
    faculty: str | None
    department: str | None
    interests: list[str]
    activity_preferences: ActivityPreferences


class MemberProfileOut(PublicProfileOut):
    """GET /users/{id}/profile."""

    # True when the viewer has blocked this member (FR-30: unblock from the profile).
    blocked_by_me: bool


class ProfileOut(PublicProfileOut):
    email: str
    updated_at: datetime | None
