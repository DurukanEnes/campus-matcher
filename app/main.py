
from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.moderation.router import admin_router as moderation_admin_router
from app.moderation.router import router as moderation_router
from app.notifications.router import router as notifications_router
from app.profiles.router import router as profiles_router
from app.routers.activities import router as activities_router
from app.routers.venues import router as venues_router

app = FastAPI(title="CampusMatcher API")
app.include_router(auth_router)
app.include_router(notifications_router)
app.include_router(moderation_router)
app.include_router(moderation_admin_router)
app.include_router(activities_router)
app.include_router(profiles_router)
app.include_router(venues_router)


@app.get("/")
def root():
    return {"message": "CampusMatcher Backend is running!"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
