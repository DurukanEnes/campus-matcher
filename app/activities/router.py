from fastapi import APIRouter, HTTPException, Response

from app.activities import service
from app.activities.schemas import ActivityCreate, ActivityOut, ActivityUpdate
from app.auth.dependencies import CurrentUser
from app.auth.schemas import ErrorResponse
from app.database.dependencies import DbSession

router = APIRouter(prefix="/activities", tags=["activities"])

_errors = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


def _http_error(exc: service.ActivityError) -> HTTPException:
    return HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": exc.message},
    )


@router.post("", response_model=ActivityOut, status_code=201, responses=_errors)
def create_activity(body: ActivityCreate, user: CurrentUser, db: DbSession) -> ActivityOut:
    """FR-06, FR-07. 422 with a code that explains a rejected post, 409 OVERLAPPING_POST."""
    try:
        return service.create_post(db, user, body)
    except service.ActivityError as exc:
        raise _http_error(exc) from exc


@router.get("/mine", response_model=list[ActivityOut], responses=_errors)
def list_my_activities(user: CurrentUser, db: DbSession) -> list[ActivityOut]:
    """FR-08: the member's own posts, by date and start time."""
    return service.list_own_posts(db, user)


@router.get("/{activity_id}", response_model=ActivityOut, responses=_errors)
def get_my_activity(activity_id: int, user: CurrentUser, db: DbSession) -> ActivityOut:
    try:
        return service.get_own_post(db, user, activity_id)
    except service.ActivityError as exc:
        raise _http_error(exc) from exc


@router.patch("/{activity_id}", response_model=ActivityOut, responses=_errors)
def edit_activity(
    activity_id: int, body: ActivityUpdate, user: CurrentUser, db: DbSession
) -> ActivityOut:
    """FR-08: only the owner, only while the post is open."""
    try:
        return service.update_post(db, user, activity_id, body)
    except service.ActivityError as exc:
        raise _http_error(exc) from exc


@router.delete("/{activity_id}", status_code=204, responses=_errors)
def delete_activity(activity_id: int, user: CurrentUser, db: DbSession) -> Response:
    """FR-08: deletes an open post with its pending requests and chats."""
    try:
        service.delete_post(db, user, activity_id)
    except service.ActivityError as exc:
        raise _http_error(exc) from exc
    return Response(status_code=204)
