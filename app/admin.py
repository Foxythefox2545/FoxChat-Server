"""Server-side FoxChat administration and user content reports."""
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func, select
from sqlalchemy.orm import Session, Mapped, mapped_column

from .database import Base, get_db
from .models import User, Message
from .chat import Story, Reel, current_account

router = APIRouter(prefix="/api/admin", tags=["FoxChat Admin"])
reports_router = APIRouter(prefix="/api/reports", tags=["FoxChat Reports"])


def admin_usernames() -> set[str]:
    return {name.strip().lower() for name in os.getenv("FOXCHAT_ADMIN_USERNAMES", "").split(",") if name.strip()}


def require_admin(user: User = Depends(current_account)) -> User:
    if user.username.lower() not in admin_usernames():
        raise HTTPException(status_code=403, detail="Admin access required.")
    return user


class AdminAction(Base):
    __tablename__ = "admin_actions"
    id: Mapped[int] = mapped_column(primary_key=True)
    admin_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    action: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[int] = mapped_column(Integer)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)


class SystemLog(Base):
    __tablename__ = "system_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    level: Mapped[str] = mapped_column(String(12), index=True)
    method: Mapped[str] = mapped_column(String(10))
    path: Mapped[str] = mapped_column(String(300), index=True)
    status_code: Mapped[int] = mapped_column(Integer, index=True)
    details: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)


class ContentReport(Base):
    __tablename__ = "content_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    target_type: Mapped[str] = mapped_column(String(16), index=True)
    target_id: Mapped[int] = mapped_column(Integer, index=True)
    reason: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)


class UserStatusInput(BaseModel):
    is_active: bool


class ReportInput(BaseModel):
    target_type: str = Field(pattern="^(user|story|reel)$")
    target_id: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)


class ReportStatusInput(BaseModel):
    status: str = Field(pattern="^(open|reviewing|resolved|dismissed)$")


def audit(db: Session, admin: User, action: str, target_type: str, target_id: int, details: str = ""):
    db.add(AdminAction(admin_user_id=admin.id, action=action, target_type=target_type,
                       target_id=target_id, details=details[:500]))
    db.commit()


@reports_router.post("", status_code=201)
def create_report(payload: ReportInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    if payload.target_type == "user":
        target = db.scalar(select(User).where(User.id == payload.target_id))
    elif payload.target_type == "story":
        target = db.get(Story, payload.target_id)
    else:
        target = db.get(Reel, payload.target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Reported item not found.")
    if payload.target_type == "user" and target.id == user.id:
        raise HTTPException(status_code=400, detail="You cannot report your own account.")
    row = ContentReport(reporter_id=user.id, target_type=payload.target_type,
                         target_id=payload.target_id, reason=payload.reason.strip())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status}


@router.get("/me")
def admin_me(admin: User = Depends(require_admin)):
    return {"is_admin": True, "username": admin.username}


@router.get("/overview")
def admin_overview(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return {
        "users": db.scalar(select(func.count(User.id))) or 0,
        "active_users": db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0,
        "messages": db.scalar(select(func.count(Message.id))) or 0,
        "stories": db.scalar(select(func.count(Story.id)).where(Story.expires_at > datetime.now(timezone.utc))) or 0,
        "reels": db.scalar(select(func.count(Reel.id))) or 0,
        "open_reports": db.scalar(select(func.count(ContentReport.id)).where(ContentReport.status == "open")) or 0,
    }


@router.get("/users")
def admin_users(q: str = "", offset: int = 0, limit: int = 50, db: Session = Depends(get_db),
                admin: User = Depends(require_admin)):
    offset = max(0, offset)
    limit = min(max(1, limit), 100)
    stmt = select(User).order_by(User.created_at.desc())
    if q.strip():
        stmt = stmt.where(User.username.ilike("%" + q.strip()[:32] + "%"))
    rows = db.scalars(stmt.offset(offset).limit(limit)).all()
    return [{"id": u.id, "username": u.username, "display_name": u.display_name,
             "is_active": u.is_active, "created_at": u.created_at} for u in rows]


@router.patch("/users/{user_id}/status")
def admin_user_status(user_id: int, payload: UserStatusInput, db: Session = Depends(get_db),
                      admin: User = Depends(require_admin)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == admin.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="You cannot disable your own admin account.")
    target.is_active = payload.is_active
    db.commit()
    audit(db, admin, "user_status_changed", "user", target.id, "is_active=" + str(payload.is_active).lower())
    return {"id": target.id, "username": target.username, "is_active": target.is_active}


@router.get("/reports")
def admin_reports(status: str = "open", offset: int = 0, limit: int = 50,
                  db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    stmt = select(ContentReport).order_by(ContentReport.created_at.desc())
    if status != "all":
        stmt = stmt.where(ContentReport.status == status)
    rows = db.scalars(stmt.offset(max(0, offset)).limit(min(max(1, limit), 100))).all()
    return [{"id": r.id, "reporter": (db.get(User, r.reporter_id).username if db.get(User, r.reporter_id) else "حساب حذف‌شده"),
             "target_type": r.target_type, "target_id": r.target_id, "reason": r.reason,
             "status": r.status, "created_at": r.created_at} for r in rows]


@router.patch("/reports/{report_id}")
def admin_report_status(report_id: int, payload: ReportStatusInput, db: Session = Depends(get_db),
                         admin: User = Depends(require_admin)):
    report = db.get(ContentReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    report.status = payload.status
    db.commit()
    audit(db, admin, "report_status_changed", "report", report.id, "status=" + payload.status)
    return {"id": report.id, "status": report.status}


@router.delete("/stories/{story_id}")
def admin_delete_story(story_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    item = db.get(Story, story_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Story not found.")
    db.delete(item)
    db.commit()
    audit(db, admin, "story_deleted", "story", story_id)
    return {"deleted": True, "id": story_id}


@router.delete("/reels/{reel_id}")
def admin_delete_reel(reel_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    item = db.get(Reel, reel_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Reel not found.")
    db.delete(item)
    db.commit()
    audit(db, admin, "reel_deleted", "reel", reel_id)
    return {"deleted": True, "id": reel_id}


@router.get("/audit")
def admin_audit(offset: int = 0, limit: int = 50, db: Session = Depends(get_db),
                admin: User = Depends(require_admin)):
    rows = db.scalars(select(AdminAction).order_by(AdminAction.created_at.desc())
                      .offset(max(0, offset)).limit(min(max(1, limit), 100))).all()
    return [{"id": row.id, "admin": (db.get(User, row.admin_user_id).username if db.get(User, row.admin_user_id) else "unknown"),
             "action": row.action, "target_type": row.target_type, "target_id": row.target_id,
             "details": row.details, "created_at": row.created_at} for row in rows]


@router.get("/logs")
def admin_system_logs(offset: int = 0, limit: int = 100, db: Session = Depends(get_db),
                      admin: User = Depends(require_admin)):
    limit = min(max(1, limit), 200)
    rows = db.scalars(select(SystemLog).order_by(SystemLog.created_at.desc())
                      .offset(max(0, offset)).limit(limit)).all()
    return [{"id": row.id, "level": row.level, "method": row.method, "path": row.path,
             "status_code": row.status_code, "details": row.details, "created_at": row.created_at}
            for row in rows]
