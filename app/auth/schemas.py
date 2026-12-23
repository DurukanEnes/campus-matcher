from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.auth import config


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class RegisterRequest(BaseModel):
    """FR-01. No role field: nobody can register as an administrator (FR-31)."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class RegisterResponse(BaseModel):
    email: str


class VerifyEmailRequest(BaseModel):
    """The password is the one sent to /auth/register."""

    email: str = Field(min_length=3, max_length=255)
    code: str = Field(min_length=1, max_length=16)
    password: str = Field(min_length=1, max_length=128)


class ResendCodeRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class PasswordResetConfirm(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    code: str = Field(min_length=1, max_length=16)
    new_password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=512)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str | None
    role: Literal["USER", "ADMIN"]
    account_type: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = int(config.ACCESS_TOKEN_TTL.total_seconds())
    user: UserOut


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail


class LoginRefusedDetail(ErrorDetail):
    # Only with ACCOUNT_SUSPENDED: when the suspension ends; null for a permanent one.
    suspended_until: datetime | None = None


class LoginRefusedResponse(BaseModel):
    detail: LoginRefusedDetail
