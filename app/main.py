import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import DataError

from app.activities import cleanup
from app.activities.router import router as activity_crud_router
from app.auth.rate_limit import RateLimitMiddleware
from app.auth.router import router as auth_router
from app.auth.schemas import ErrorResponse
from app.chat.router import router as chat_router
from app.errors import data_error_handler, validation_error_handler
from app.moderation.router import admin_router as moderation_admin_router
from app.moderation.router import router as moderation_router
from app.notifications.router import router as notifications_router
from app.profiles.router import router as profiles_router
from app.routers.activities import router as activities_router
from app.routers.join_requests import router as join_requests_router
from app.routers.venues import router as venues_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # End-of-day deletion (WBS-4.2): catches up at start, then runs at 23:59.
    task = asyncio.create_task(cleanup.run_forever())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title="CampusMatcher API",
    lifespan=lifespan,
    responses={422: {"model": ErrorResponse, "description": "VALIDATION_ERROR: a field is missing or wrong."}},
)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(DataError, data_error_handler)
# NFR-15: over 100 requests a minute per member or IP address answer 429 (WBS-2.4).
app.add_middleware(RateLimitMiddleware)
app.include_router(auth_router)
app.include_router(activity_crud_router)
app.include_router(notifications_router)
app.include_router(moderation_router)
app.include_router(moderation_admin_router)
app.include_router(activities_router)
app.include_router(profiles_router)
app.include_router(join_requests_router)
app.include_router(chat_router)
app.include_router(venues_router)


@app.get("/")
def root():
    return {"message": "CampusMatcher Backend is running!"}


@app.get("/health")
def health_check():
    return {"status": "ok"}