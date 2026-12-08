"""Block, report, and suspension endpoints (WBS-8.1).

Member endpoints: /blocks, /reports. Administrator endpoints: /admin/...
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, Response

from app.auth.dependencies import AdminUser, CurrentUser
from app.auth.schemas import ErrorResponse
from app.auth.service import AuthError
from app.database.dependencies import DbSession
from app.moderation import service
from app.moderation.schemas import (
    BlockedMemberOut,
    BlockRequest,
    ReportCreatedOut,
    ReportDetailOut,
    ReportOut,
    ReportRequest,
    SuspendRequest,
    SuspensionOut,
)

router = APIRouter(tags=["moderation"])
admin_router = APIRouter(prefix="/admin", tags=["admin"])


def _error(exc: AuthError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})


def _responses(*codes: int) -> dict:
    return {code: {"model": ErrorResponse} for code in (401, *codes)}


# --- Blocks ---------------------------------------------------------------------


@router.post("/blocks", status_code=201, responses=_responses(400, 404))
def block_member(body: BlockRequest, user: CurrentUser, db: DbSession, response: Response) -> dict:
    """FR-20. 201 for a new block, 200 if it already existed. Declines the
    pending requests between the two members and cancels their match."""
    try:
        created = service.block(db, user, body.user_id)
    except AuthError as exc:
        raise _error(exc) from exc
    if not created:
        response.status_code = 200
    return {"user_id": body.user_id, "blocked": True}


@router.get("/blocks", response_model=list[BlockedMemberOut], responses=_responses())
def list_blocked_members(user: CurrentUser, db: DbSession) -> list[BlockedMemberOut]:
    """FR-30: the members the user has blocked, newest first."""
    return service.blocked_members(db, user)


@router.delete("/blocks/{user_id}", status_code=204, responses=_responses())
def unblock_member(user_id: int, user: CurrentUser, db: DbSession) -> Response:
    """FR-30. 204 also if there was no block."""
    service.unblock(db, user, user_id)
    return Response(status_code=204)


# --- Reports ----------------------------------------------------------------------


@router.post("/reports", status_code=201, response_model=ReportCreatedOut, responses=_responses(400, 404))
def report(body: ReportRequest, user: CurrentUser, db: DbSession) -> ReportCreatedOut:
    """FR-21. Report a member (reported_user_id) or a post (post_id; its owner
    is the reported member). The reported member is not told."""
    try:
        created = service.create_report(db, user, body)
    except AuthError as exc:
        raise _error(exc) from exc
    return ReportCreatedOut(id=created.id, status=created.status)


# --- Admin --------------------------------------------------------------------------


@admin_router.get("/reports", response_model=list[ReportOut], responses=_responses(403))
def list_reports(
    admin: AdminUser, db: DbSession, status: Literal["open", "handled", "all"] = "open"
) -> list[ReportOut]:
    """FR-22. open (default): PENDING and REVIEWING, oldest first."""
    return service.list_reports(db, status)


@admin_router.get("/reports/{report_id}", response_model=ReportDetailOut, responses=_responses(403, 404))
def get_report(report_id: int, admin: AdminUser, db: DbSession) -> ReportDetailOut:
    """The report, the reported member's profile, and earlier reports about them."""
    try:
        return service.report_detail(db, report_id)
    except AuthError as exc:
        raise _error(exc) from exc


@admin_router.post(
    "/reports/{report_id}/dismiss", response_model=ReportDetailOut, responses=_responses(403, 404, 409)
)
def dismiss_report(report_id: int, admin: AdminUser, db: DbSession) -> ReportDetailOut:
    try:
        return service.dismiss_report(db, admin, report_id)
    except AuthError as exc:
        raise _error(exc) from exc


@admin_router.post(
    "/reports/{report_id}/suspend",
    response_model=ReportDetailOut,
    responses=_responses(400, 403, 404, 409),
)
def suspend_reported_member(
    report_id: int, body: SuspendRequest, admin: AdminUser, db: DbSession
) -> ReportDetailOut:
    """FR-22: suspends the reported member for 1_DAY, 7_DAYS, or PERMANENT,
    signs them out, and marks the report RESOLVED."""
    try:
        return service.suspend_from_report(db, admin, report_id, body.duration)
    except AuthError as exc:
        raise _error(exc) from exc


@admin_router.post(
    "/users/{user_id}/suspend", response_model=SuspensionOut, responses=_responses(400, 403, 404)
)
def suspend_member(user_id: int, body: SuspendRequest, admin: AdminUser, db: DbSession) -> SuspensionOut:
    """Suspends a member without a report (e.g. a repeated offence)."""
    try:
        return service.suspend_user(db, admin, user_id, body.duration)
    except AuthError as exc:
        raise _error(exc) from exc


@admin_router.post(
    "/users/{user_id}/lift-suspension", response_model=SuspensionOut, responses=_responses(403, 404, 409)
)
def lift_suspension(user_id: int, admin: AdminUser, db: DbSession) -> SuspensionOut:
    """FR-22: ends a suspension early; the member can log in again."""
    try:
        return service.lift_suspension(db, admin, user_id)
    except AuthError as exc:
        raise _error(exc) from exc
