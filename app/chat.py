"""Authenticated chat, story and short-video API for FoxChat."""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select, or_
from sqlalchemy.orm import Session, Mapped, mapped_column

from .database import Base, get_db
from .models import User, Conversation, ConversationMember, Message, utc_now

router = APIRouter(prefix="/api", tags=["FoxChat"])

FOXID_ME_URL = os.getenv("FOXID_ME_URL", "https://foxid-api.onrender.com/api/v1/accounts/me")


class Story(Base):
    __tablename__ = "stories"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(index=True)
    caption: Mapped[str] = mapped_column(default="", nullable=False)
    media_url: Mapped[Optional[str]] = mapped_column(nullable=True)
    media_type: Mapped[str] = mapped_column(default="text")
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(index=True)


class Reel(Base):
    __tablename__ = "reels"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(index=True)
    caption: Mapped[str] = mapped_column(default="", nullable=False)
    video_url: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class MessageInput(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class ConversationInput(BaseModel):
    username: str = Field(min_length=3, max_length=32)


class StoryInput(BaseModel):
    caption: str = Field(default="", max_length=500)
    media_url: Optional[HttpUrl] = None
    media_type: str = Field(default="text", pattern="^(text|image|video)$")


class ReelInput(BaseModel):
    caption: str = Field(default="", max_length=500)
    video_url: HttpUrl


def current_account(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="FoxID bearer token required.")
    try:
        response = httpx.get(FOXID_ME_URL, headers={"Authorization": authorization}, timeout=8.0)
        if response.status_code != 200:
            raise HTTPException(status_code=401, detail="FoxID session is invalid or expired.")
        account = response.json()
        username = account.get("username")
        if not username:
            raise HTTPException(status_code=401, detail="FoxID account response is invalid.")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="FoxID is temporarily unavailable.")
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(username=username, display_name=username)
        db.add(user)
        db.commit()
        db.refresh(user)
    if not user.is_active:
        raise HTTPException(status_code=403, detail="FoxChat account is disabled.")
    return user


def member_conversation(db: Session, conversation_id: int, user_id: int):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    member = db.scalar(select(ConversationMember).where(
        ConversationMember.conversation_id == conversation_id,
        ConversationMember.user_id == user_id,
    ))
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this conversation.")
    return conversation


@router.get("/chat/me")
def chat_me(user: User = Depends(current_account)):
    return {"id": user.id, "username": user.username, "display_name": user.display_name}


@router.get("/chat/conversations")
def list_conversations(db: Session = Depends(get_db), user: User = Depends(current_account)):
    memberships = db.scalars(select(ConversationMember).where(ConversationMember.user_id == user.id)).all()
    result = []
    for membership in memberships:
        conv = db.get(Conversation, membership.conversation_id)
        if conv is None:
            continue
        members = db.scalars(select(ConversationMember).where(ConversationMember.conversation_id == conv.id)).all()
        names = [db.get(User, m.user_id).username for m in members if db.get(User, m.user_id)]
        last = db.scalar(select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at.desc()).limit(1))
        result.append({"id": conv.id, "title": conv.title, "is_group": conv.is_group, "members": names,
                       "last_message": last.body if last else "", "updated_at": last.created_at if last else conv.created_at})
    return sorted(result, key=lambda x: x["updated_at"], reverse=True)


@router.post("/chat/conversations", status_code=201)
def create_conversation(payload: ConversationInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    if payload.username.lower() == user.username.lower():
        raise HTTPException(status_code=400, detail="You cannot start a chat with yourself.")
    other = db.scalar(select(User).where(User.username == payload.username))
    if other is None:
        raise HTTPException(status_code=404, detail="FoxChat user not found yet. They must sign in once first.")
    existing = db.scalar(select(Conversation.id).join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(Conversation.is_group.is_(False), ConversationMember.user_id == user.id,
               Conversation.id.in_(select(ConversationMember.conversation_id).where(ConversationMember.user_id == other.id))))
    if existing:
        return {"id": existing, "created": False}
    conv = Conversation(is_group=False, title=None)
    db.add(conv)
    db.flush()
    db.add_all([ConversationMember(conversation_id=conv.id, user_id=user.id),
                ConversationMember(conversation_id=conv.id, user_id=other.id)])
    db.commit()
    return {"id": conv.id, "created": True}


@router.get("/chat/conversations/{conversation_id}/messages")
def list_messages(conversation_id: int, before_id: int | None = None, limit: int = Query(50, ge=1, le=100),
                  db: Session = Depends(get_db), user: User = Depends(current_account)):
    member_conversation(db, conversation_id, user.id)
    query = select(Message).where(Message.conversation_id == conversation_id)
    if before_id:
        query = query.where(Message.id < before_id)
    rows = db.scalars(query.order_by(Message.id.desc()).limit(limit)).all()
    rows.reverse()
    return [{"id": m.id, "sender": db.get(User, m.sender_id).username if db.get(User, m.sender_id) else "unknown",
             "body": m.body, "created_at": m.created_at, "edited_at": m.edited_at} for m in rows]


@router.post("/chat/conversations/{conversation_id}/messages", status_code=201)
def send_message(conversation_id: int, payload: MessageInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    member_conversation(db, conversation_id, user.id)
    message = Message(conversation_id=conversation_id, sender_id=user.id, body=payload.body.strip(), message_type="text")
    if not message.body:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    db.add(message)
    db.commit()
    db.refresh(message)
    return {"id": message.id, "sender": user.username, "body": message.body, "created_at": message.created_at}


@router.get("/stories")
def list_stories(db: Session = Depends(get_db), user: User = Depends(current_account)):
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(Story).where(Story.expires_at > now).order_by(Story.created_at.desc()).limit(100)).all()
    return [{"id": s.id, "username": db.get(User, s.user_id).username, "caption": s.caption,
             "media_url": s.media_url, "media_type": s.media_type, "created_at": s.created_at,
             "expires_at": s.expires_at} for s in rows]


@router.post("/stories", status_code=201)
def create_story(payload: StoryInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    if payload.media_type != "text" and not payload.media_url:
        raise HTTPException(status_code=400, detail="A media URL is required for image or video stories.")
    story = Story(user_id=user.id, caption=payload.caption, media_url=str(payload.media_url) if payload.media_url else None,
                  media_type=payload.media_type, expires_at=datetime.now(timezone.utc) + timedelta(hours=24))
    db.add(story)
    db.commit()
    db.refresh(story)
    return {"id": story.id, "expires_at": story.expires_at}


@router.get("/reels")
def list_reels(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
               db: Session = Depends(get_db), user: User = Depends(current_account)):
    rows = db.scalars(select(Reel).order_by(Reel.created_at.desc()).offset(offset).limit(limit)).all()
    return [{"id": r.id, "username": db.get(User, r.user_id).username, "caption": r.caption,
             "video_url": r.video_url, "created_at": r.created_at} for r in rows]


@router.post("/reels", status_code=201)
def create_reel(payload: ReelInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    reel = Reel(user_id=user.id, caption=payload.caption, video_url=str(payload.video_url))
    db.add(reel)
    db.commit()
    db.refresh(reel)
    return {"id": reel.id, "created_at": reel.created_at}
