from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NOTE_MAX_LENGTH = 300


def _clean_note(value: str | None) -> str | None:
    """A blank note is the same as no note."""
    if value is None:
        return None
    return value.strip() or None


def _local_time(value: time | None) -> time | None:
    """All times are Istanbul time; one with a UTC offset cannot be compared with them."""
    if value is not None and value.tzinfo is not None:
        raise ValueError("Send the time without a UTC offset, e.g. 19:00.")
    return value


class ActivityCreate(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    venue_id: int
    planned_date: date
    start_time: time
    end_time: time
    note: str | None = Field(default=None, max_length=NOTE_MAX_LENGTH)

    _strip_note = field_validator("note")(_clean_note)
    _check_times = field_validator("start_time", "end_time")(_local_time)


class ActivityUpdate(BaseModel):
    """Only the fields that are sent change; `note: null` clears the note."""

    category: str | None = Field(default=None, min_length=1, max_length=100)
    venue_id: int | None = None
    planned_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    note: str | None = Field(default=None, max_length=NOTE_MAX_LENGTH)

    _strip_note = field_validator("note")(_clean_note)
    _check_times = field_validator("start_time", "end_time")(_local_time)

    @model_validator(mode="after")
    def _something_to_change(self) -> "ActivityUpdate":
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change.")
        for name in ("category", "venue_id", "planned_date", "start_time", "end_time"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be empty.")
        return self


class VenueOut(BaseModel):
    id: int
    name: str


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: str
    venue: VenueOut
    planned_date: date
    start_time: time
    end_time: time
    note: str | None
    status: Literal["OPEN", "MATCHED", "CLOSED"]
    created_at: datetime
    updated_at: datetime
