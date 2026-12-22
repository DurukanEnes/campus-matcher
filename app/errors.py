"""One error body for every answer of the API: {"detail": {"code", "message"}}."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

VALIDATION_ERROR = "VALIDATION_ERROR"


def _first_problem(exc: RequestValidationError) -> str:
    """Names the field and the problem; the sent value is never repeated (it can be a password)."""
    problem = exc.errors()[0]
    # ("body", "note") -> "note"; a broken JSON body has only a position, not a field.
    field = ".".join(part for part in problem["loc"][1:] if isinstance(part, str))
    message = problem["msg"].removeprefix("Value error, ")
    return f"{field}: {message}" if field else message


async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": {"code": VALIDATION_ERROR, "message": _first_problem(exc)}},
    )


async def data_error_handler(_request: Request, _exc: DataError) -> JSONResponse:
    """A value the database cannot store, e.g. a NUL character in a text: the request is
    wrong, not the server. The database session is rolled back when it closes."""
    return JSONResponse(
        status_code=422,
        content={"detail": {"code": VALIDATION_ERROR, "message": "A value contains characters that cannot be saved."}},
    )
