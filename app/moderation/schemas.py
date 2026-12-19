"""Block, report, and suspension API contract (WBS-8.1, FR-20 to FR-23, FR-30)."""

from datetime import date, datetime, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.profiles.schemas import PublicProfileOut

ReportReason = Literal["HARASSMENT", "SPAM", "INAPPROPRIATE_BEHAVIOR", "OTHER"]
ReportStatus = Literal["PENDING", "REVIEWING", "RESOLVED", "DISMISSED"]
SuspensionDuration = Literal["1_DAY", "7_DAYS", "PERMANENT"]


# --- Blocks ---------------------------------------------------------------------


class BlockRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: int


class BlockedMemberOut(BaseModel):
    user_id: int
    display_name: str | None
    blocked_at: datetime


# --- Reports ----------------------------------------------------------------------


class ReportRequest(BaseModel):
    """A report about a member, or about a post (its owner is the reported member)."""

    model_config = ConfigDict(extra="forbid")

    reported_user_id: int | None = None
    post_id: int | None = None
    reason: ReportReason
    details: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None

    @model_validator(mode="after")
    def _has_target(self):
        if self.reported_user_id is None and self.post_id is None:
            raise ValueError("Send reported_user_id or post_id.")
        if self.details == "":
            self.details = None
        return self


class ReportCreatedOut(BaseModel):
    id: int
    status: ReportStatus


# --- Admin --------------------------------------------------------------------------


class MemberSummary(BaseModel):
    user_id: int
    display_name: str | None


class ReportedMemberOut(MemberSummary):
    email: str
    status: str
    suspended_until: datetime | None


class ReportedPostOut(BaseModel):
    id: int
    category: str
    venue: str
    planned_date: date
    start_time: time
    end_time: time
    note: str | None
    status: str


class ReportOut(BaseModel):
    id: int
    reason: ReportReason
    details: str | None
    status: ReportStatus
    created_at: datetime
    reviewed_at: datetime | None
    # None after the member deleted their account (FR-25).
    reporter: MemberSummary | None
    reported_member: ReportedMemberOut | None
    # None for a member report, or when the post was deleted at the end of its day.
    post: ReportedPostOut | None
    # Other reports about the same member (UC-13 step 4).
    earlier_report_count: int


class EarlierReportOut(BaseModel):
    id: int
    reason: ReportReason
    status: ReportStatus
    created_at: datetime


class EvidenceProfileOut(BaseModel):
    """The part of the reported member's profile kept as evidence (no e-mail address)."""

    user_id: int
    display_name: str | None
    faculty: str | None
    department: str | None
    interests: list[str]


class EvidenceMessageOut(BaseModel):
    sender_id: int
    content: str
    sent_at: datetime | None


class ReportEvidenceOut(BaseModel):
    """What the report saved when it was submitted (FR-29). Administrators only (NFR-04)."""

    post: ReportedPostOut | None
    reported_member_profile: EvidenceProfileOut
    messages: list[EvidenceMessageOut]


class ReportDetailOut(ReportOut):
    reported_member_profile: PublicProfileOut | None
    earlier_reports: list[EarlierReportOut]
    # None for a handled report, a report older than 7 days, or one made before evidence was saved.
    evidence: ReportEvidenceOut | None = None


class SuspendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration: SuspensionDuration


class SuspensionOut(BaseModel):
    user_id: int
    status: str
    suspended_until: datetime | None = Field(
        description="End of the suspension; null while the account is active or permanently suspended."
    )
