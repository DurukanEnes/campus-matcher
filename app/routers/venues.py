
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import auth_exception
from app.database.models.catalog import Category, Venue
from app.notifications.dependencies import get_db

router = APIRouter(
    prefix="/venues",
    tags=["Venues"],
)

@router.get("", include_in_schema=False)
@router.get("/")
def get_venues(
    category: str,
    db: Session = Depends(get_db),  # noqa: B008
):
    category_record = db.scalar(
        select(Category).where(Category.name == category)
    )

    if category_record is None:
        raise auth_exception(422, "UNKNOWN_CATEGORY", "Choose library, gym, or cafeteria as the category.")

    venues = db.scalars(
        select(Venue)
        .where(Venue.category_id == category_record.id)
        .order_by(Venue.name)
    ).all()

    return [
        {
            "id": venue.id,
            "name": venue.name,
            "category": category_record.name,
        }
        for venue in venues
    ]
