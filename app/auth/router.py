from fastapi import APIRouter, HTTPException, Response

from app.auth import password_reset, registration, service
from app.auth.dependencies import CurrentUser, auth_exception
from app.auth.schemas import (
    ErrorResponse,
    LoginRefusedResponse,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    ResendCodeRequest,
    TokenResponse,
    UserOut,
    VerifyEmailRequest,
)
from app.database.dependencies import DbSession

router = APIRouter(prefix="/auth", tags=["auth"])

_errors = {401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}}


def _token_response(issued: service.IssuedTokens) -> TokenResponse:
    return TokenResponse(
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        user=UserOut.model_validate(issued.user),
    )


def _registration_exception(exc: service.AuthError) -> HTTPException:
    """The error body; a 429 (code limit, login lock) also gets Retry-After,
    and ACCOUNT_SUSPENDED the end of the suspension (null: permanent)."""
    if isinstance(exc, service.AccountSuspended):
        ends = exc.suspended_until
        return HTTPException(
            status_code=exc.status_code,
            detail={
                "code": exc.code,
                "message": exc.message,
                "suspended_until": ends.isoformat() if ends else None,
            },
        )
    retry_after = getattr(exc, "retry_after_seconds", None)
    if retry_after is not None:
        return HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
            headers={"Retry-After": str(retry_after)},
        )
    return auth_exception(exc.status_code, exc.code, exc.message)


@router.post(
    "/register",
    status_code=201,
    response_model=RegisterResponse,
    responses={code: {"model": ErrorResponse} for code in (400, 409, 429, 503)},
)
def register(body: RegisterRequest, db: DbSession) -> RegisterResponse:
    """FR-01, FR-02. Creates an unverified account and e-mails a 6-digit code.
    400 INVALID_EMAIL_DOMAIN or WEAK_PASSWORD, 409 EMAIL_TAKEN,
    429 CODE_RATE_LIMITED with Retry-After when no code can be sent and none is still valid,
    503 EMAIL_UNAVAILABLE (the account is kept; use /auth/resend-code)."""
    try:
        email = registration.register(db, body.email, body.password, body.display_name)
    except service.AuthError as exc:
        raise _registration_exception(exc) from exc
    return RegisterResponse(email=email)


@router.post(
    "/verify-email",
    response_model=TokenResponse,
    responses={code: {"model": ErrorResponse} for code in (400, 409)},
)
def verify_email(body: VerifyEmailRequest, db: DbSession) -> TokenResponse:
    """FR-02. Activates the account and signs the member in.
    400 INVALID_CODE, CODE_EXPIRED, or TOO_MANY_ATTEMPTS (request a new code).
    409 REGISTRATION_CHANGED: the address was registered again with another password."""
    try:
        return _token_response(registration.verify_email(db, body.email, body.code, body.password))
    except service.AuthError as exc:
        raise _registration_exception(exc) from exc


@router.post(
    "/resend-code",
    status_code=204,
    responses={code: {"model": ErrorResponse} for code in (429, 503)},
)
def resend_code(body: ResendCodeRequest, db: DbSession) -> Response:
    """FR-02. 204 also for unknown or verified addresses (nothing is sent).
    429 CODE_RATE_LIMITED with Retry-After: once a minute, 5 times an hour."""
    try:
        registration.resend_code(db, body.email)
    except service.AuthError as exc:
        raise _registration_exception(exc) from exc
    return Response(status_code=204)


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": LoginRefusedResponse},
        429: {"model": ErrorResponse},
    },
)
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    """FR-03. 401 INVALID_CREDENTIALS, 403 EMAIL_NOT_VERIFIED or ACCOUNT_SUSPENDED
    (with suspended_until; null for a permanent suspension),
    429 LOGIN_LOCKED with Retry-After after 5 failed logins in 15 minutes (NFR-15);
    429 RATE_LIMITED with Retry-After while another login for the same address is in progress."""
    try:
        return _token_response(service.login(db, body.email, body.password))
    except service.AuthError as exc:
        raise _registration_exception(exc) from exc


@router.post(
    "/password-reset/request",
    status_code=204,
    responses={code: {"model": ErrorResponse} for code in (429, 503)},
)
def request_password_reset(body: PasswordResetRequest, db: DbSession) -> Response:
    """FR-24. E-mails a 6-digit code to an active account. 204 also for unknown,
    unverified, or suspended addresses (nothing is sent).
    429 CODE_RATE_LIMITED with Retry-After, 503 EMAIL_UNAVAILABLE."""
    try:
        password_reset.request_reset(db, body.email)
    except service.AuthError as exc:
        raise _registration_exception(exc) from exc
    return Response(status_code=204)


@router.post(
    "/password-reset/confirm",
    status_code=204,
    responses={400: {"model": ErrorResponse}},
)
def confirm_password_reset(body: PasswordResetConfirm, db: DbSession) -> Response:
    """FR-24. Sets the new password, ends every session, and lifts the login lock.
    400 WEAK_PASSWORD, INVALID_CODE, CODE_EXPIRED, or TOO_MANY_ATTEMPTS."""
    try:
        password_reset.confirm_reset(db, body.email, body.code, body.new_password)
    except service.AuthError as exc:
        raise _registration_exception(exc) from exc
    return Response(status_code=204)


@router.post("/refresh", response_model=TokenResponse, responses=_errors)
def refresh(body: RefreshRequest, db: DbSession) -> TokenResponse:
    """Returns a new token pair; the refresh token sent here stops working."""
    try:
        return _token_response(service.refresh(db, body.refresh_token))
    except service.AuthError as exc:
        raise auth_exception(exc.status_code, exc.code, exc.message) from exc


@router.post("/logout", status_code=204)
def logout(body: RefreshRequest, db: DbSession) -> Response:
    """Ends the session of this device. Works with an expired access token and
    answers 204 even for an unknown token."""
    service.logout(db, body.refresh_token)
    return Response(status_code=204)


@router.get("/me", response_model=UserOut, responses=_errors)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
