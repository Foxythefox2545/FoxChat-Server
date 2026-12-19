"""FoxChat session inspection endpoint."""
from fastapi import APIRouter, Request
from sqlalchemy import select

from ..database import SessionLocal
from ..models import User

router = APIRouter(tags=["authentication"])


@router.get("/auth/me")
def current_user(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return {"authenticated": False}

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
        if user is None:
            request.session.clear()
            return {"authenticated": False}
        return {
            "authenticated": True,
            "user": {
                "id": user.id,
                "username": user.username,
                "display_name": user.display_name,
            },
            "provider": request.session.get("auth_provider"),
        }
