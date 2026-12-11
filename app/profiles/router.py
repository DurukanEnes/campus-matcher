from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.auth.dependencies import CurrentUser
from app.auth.schemas import ErrorResponse
from app.auth.service import AuthError
from app.database.dependencies import DbSession
from app.profiles import deletion, service
from app.profiles.schemas import MemberProfileOut, ProfileOut, ProfileUpdate

router = APIRouter(prefix="/users", tags=["profiles"])


def _error(exc: AuthError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


@router.delete("/me", status_code=204, responses={code: {"model": ErrorResponse} for code in (401, 409)})
def delete_my_account(body: DeleteAccountRequest, user: CurrentUser, db: DbSession) -> Response:
    try:
        deletion.delete_account(db, user, body.password)
    except AuthError as exc:
        raise _error(exc) from exc
    return Response(status_code=204)


@router.get("/me/profile", response_model=ProfileOut, responses={401: {"model": ErrorResponse}})
def get_my_profile(user: CurrentUser) -> ProfileOut:
    """FR-05, FR-34 (UC-03 step 2)."""
    return service.own_profile(user)


@router.patch(
    "/me/profile",
    response_model=ProfileOut,
    responses={code: {"model": ErrorResponse} for code in (400, 401)},
)
def update_my_profile(body: ProfileUpdate, user: CurrentUser, db: DbSession) -> ProfileOut:
    """Changes only the fields that are sent. 422 for an empty display name or
    a field over its limit; 400 UNKNOWN_CATEGORY for an unknown category."""
    try:
        return service.update_profile(db, user, body)
    except AuthError as exc:
        raise _error(exc) from exc


@router.get(
    "/{user_id}/profile",
    response_model=MemberProfileOut,
    responses={code: {"model": ErrorResponse} for code in (401, 404)},
)
def get_member_profile(user_id: int, user: CurrentUser, db: DbSession) -> MemberProfileOut:
    """Another member's profile, e.g. a requester's (FR-14); no e-mail address."""
    try:
        return service.public_profile(db, user, user_id)
    except AuthError as exc:
        raise _error(exc) from exc
