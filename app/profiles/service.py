"""Profile logic (WBS-3.1, FR-05, FR-34). FastAPI-free."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.service import AuthError, counts_as_active
from app.database.models import Block, Category, User, UserProfile
from app.profiles.schemas import (
    ActivityPreferences,
    MemberProfileOut,
    ProfileOut,
    ProfileUpdate,
    PublicProfileOut,
)

PROFILE_NOT_FOUND = (404, "PROFILE_NOT_FOUND", "This member was not found.")
DISPLAY_NAME_REQUIRED = (400, "DISPLAY_NAME_REQUIRED", "Enter your name.")


def _unknown_categories(names: list[str]) -> tuple[int, str, str]:
    return (400, "UNKNOWN_CATEGORY", f"Unknown activity category: {', '.join(names)}.")


def _preferences(profile: UserProfile | None) -> ActivityPreferences:
    stored = (profile.activity_preferences if profile else None) or {}
    return ActivityPreferences(categories=stored.get("categories", []))


def _public(user: User) -> dict:
    profile = user.profile
    return {
        "user_id": user.id,
        "display_name": profile.full_name if profile else None,
        "faculty": profile.faculty if profile else None,
        "department": profile.department if profile else None,
        "interests": list(profile.interests) if profile else [],
        "activity_preferences": _preferences(profile),
    }


def own_profile(user: User) -> ProfileOut:
    profile = user.profile
    return ProfileOut(
        **_public(user),
        email=user.email,
        updated_at=profile.updated_at if profile else None,
    )


def profile_view(user: User) -> PublicProfileOut:
    """The public part of any account's profile, e.g. for an administrator."""
    return PublicProfileOut(**_public(user))


def public_profile(db: Session, viewer: User, user_id: int) -> MemberProfileOut:
    """Another member's profile. Pending and suspended accounts are not shown (a
    suspension whose time is over no longer counts), and a member who blocked the viewer
    looks like an unknown member (the block is not revealed, FR-20). The blocker still
    sees the profile, to unblock."""
    user = db.get(User, user_id)
    if (
        not counts_as_active(user)
        or db.get(Block, (user_id, viewer.id)) is not None
    ):
        raise AuthError(*PROFILE_NOT_FOUND)
    blocked_by_me = db.get(Block, (viewer.id, user_id)) is not None
    return MemberProfileOut(**_public(user), blocked_by_me=blocked_by_me)


def _canonical_categories(db: Session, names: list[str]) -> list[str]:
    """Maps the names to their spelling in the categories table, ignoring case."""
    if not names:
        return []
    found = {
        name.casefold(): name
        for name in db.scalars(
            select(Category.name).where(func.lower(Category.name).in_([n.lower() for n in names]))
        )
    }
    unknown = [name for name in names if name.casefold() not in found]
    if unknown:
        raise AuthError(*_unknown_categories(unknown))
    return [found[name.casefold()] for name in names]


def update_profile(db: Session, user: User, changes: ProfileUpdate) -> ProfileOut:
    """UC-03 steps 3-4. Only the fields sent in the request change."""
    sent = changes.model_fields_set
    categories = None
    if "activity_preferences" in sent:
        categories = _canonical_categories(db, changes.activity_preferences.categories)

    profile = db.get(UserProfile, user.id)
    if profile is None:
        # Accounts made without registration (e.g. the first administrator).
        if "display_name" not in sent:
            raise AuthError(*DISPLAY_NAME_REQUIRED)
        profile = UserProfile(
            user_id=user.id,
            full_name=changes.display_name,
            interests=[],
            activity_preferences={},
        )
        db.add(profile)

    if "display_name" in sent:
        profile.full_name = changes.display_name
    if "faculty" in sent:
        profile.faculty = changes.faculty
    if "department" in sent:
        profile.department = changes.department
    if "interests" in sent:
        # New objects, so SQLAlchemy sees the change of the JSON columns.
        profile.interests = list(changes.interests)
    if categories is not None:
        profile.activity_preferences = {**(profile.activity_preferences or {}), "categories": categories}

    db.commit()
    db.refresh(user)
    return own_profile(user)
