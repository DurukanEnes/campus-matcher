from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Block(Base):
    __tablename__ = "blocks"

    __table_args__ = (
        CheckConstraint(
            "blocker_id <> blocked_id",
            name="ck_blocks_different_users",
        ),
    )

    blocker_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    blocked_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

class Report(Base):
    __tablename__ = "reports"

    __table_args__ = (
        CheckConstraint(
            "reporter_id <> reported_user_id",
            name="ck_reports_different_users",
        ),
        CheckConstraint(
            "reason IN ('HARASSMENT', 'SPAM', 'INAPPROPRIATE_BEHAVIOR', 'OTHER')",
            name="ck_reports_reason",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'REVIEWING', 'RESOLVED', 'DISMISSED')",
            name="ck_reports_status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    # Both become NULL when the member deletes their account (FR-25): the report
    # and its evidence stay until the report is handled (FR-29).
    reporter_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    reported_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Set when a post is reported (FR-21); the post itself is deleted at the
    # end of its day, so the reference becomes NULL then.
    reported_post_id: Mapped[int | None] = mapped_column(
        ForeignKey("activity_posts.id", ondelete="SET NULL"),
        nullable=True,
    )

    reviewed_by_admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    reason: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    details: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Evidence copied when the report is submitted (FR-29, WBS-4.4): the reported
    # post, the reported member's public profile, and the chat messages between
    # the two members. It has no foreign keys, so it outlives the 23:59 deletion.
    # It is set to NULL when the report is handled, and at the latest 7 days
    # after created_at. NULL for reports made before this column existed.
    evidence: Mapped[dict | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'PENDING'"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )