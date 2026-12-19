"""Authenticated chat, media upload and WebRTC signalling for FoxChat."""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import LargeBinary, String, Text, DateTime, ForeignKey, Integer, select, and_
from sqlalchemy.orm import Session, Mapped, mapped_column

from .database import Base, get_db
from .models import User, UserProfile, Conversation, ConversationMember, Message, utc_now

router = APIRouter(prefix="/api", tags=["FoxChat"])
FOXID_ME_URL = os.getenv("FOXID_ME_URL", "https://foxid-api.onrender.com/api/v1/accounts/me")
MAX_VIDEO_BYTES = 20 * 1024 * 1024
MAX_AUDIO_BYTES = 8 * 1024 * 1024
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PROFILE_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {
    "video/mp4", "video/webm", "video/quicktime",
    "audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav", "audio/x-wav",
    "image/jpeg", "image/png", "image/webp", "image/gif",
}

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

class MediaAsset(Base):
    __tablename__ = "media_assets"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(180))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

class MessageMedia(Base):
    __tablename__ = "message_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    media_id: Mapped[int] = mapped_column(ForeignKey("media_assets.id", ondelete="CASCADE"), unique=True)
    kind: Mapped[str] = mapped_column(String(16))

class CallSession(Base):
    __tablename__ = "call_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    caller_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    callee_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    call_type: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(16), default="ringing", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

class CallSignal(Base):
    __tablename__ = "call_signals"
    id: Mapped[int] = mapped_column(primary_key=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("call_sessions.id", ondelete="CASCADE"), index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    signal_type: Mapped[str] = mapped_column(String(24))
    payload: Mapped[str] = mapped_column(Text, default="")

class MessageInput(BaseModel):
    body: str = Field(min_length=1, max_length=4000)

class MessageEditInput(BaseModel):
    body: str = Field(min_length=1, max_length=4000)

class ConversationInput(BaseModel):
    username: str = Field(min_length=3, max_length=32)

class GroupConversationInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    usernames: list[str] = Field(min_length=1, max_length=49)

class AddGroupMemberInput(BaseModel):
    username: str = Field(min_length=3, max_length=32)

class StoryInput(BaseModel):
    caption: str = Field(default="", max_length=500)
    media_url: Optional[HttpUrl] = None
    media_type: str = Field(default="text", pattern="^(text|image|video)$")

class ReelInput(BaseModel):
    caption: str = Field(default="", max_length=500)
    video_url: Optional[HttpUrl] = None

class CallInput(BaseModel):
    conversation_id: int
    call_type: str = Field(pattern="^(audio|video)$")

class SignalInput(BaseModel):
    signal_type: str = Field(pattern="^(offer|answer|ice-candidate|hangup|reject)$")
    payload: str = Field(default="", max_length=64000)

def current_account(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="FoxID bearer token required.")
    try:
        response = httpx.get(FOXID_ME_URL, headers={"Authorization": authorization}, timeout=8.0)
        if response.status_code != 200:
            raise HTTPException(status_code=401, detail="FoxID session is invalid or expired.")
        username = response.json().get("username")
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

def get_call_for_user(db: Session, call_id: int, user_id: int):
    call = db.get(CallSession, call_id)
    if call is None:
        raise HTTPException(status_code=404, detail="Call not found.")
    if user_id not in (call.caller_id, call.callee_id):
        raise HTTPException(status_code=403, detail="This call is not yours.")
    return call

def profile_payload(db: Session, user: User):
    profile = db.get(UserProfile, user.id)
    return {"username": user.username, "display_name": user.display_name,
            "avatar_media_id": profile.avatar_media_id if profile else None,
            "banner_media_id": profile.banner_media_id if profile else None,
            "updated_at": profile.updated_at if profile else None}

@router.get("/chat/me")
def chat_me(db: Session = Depends(get_db), user: User = Depends(current_account)):
    return {"id": user.id, **profile_payload(db, user)}

@router.get("/profile")
def get_own_profile(db: Session = Depends(get_db), user: User = Depends(current_account)):
    return profile_payload(db, user)

@router.get("/profiles/{username}")
def get_public_profile(username: str, db: Session = Depends(get_db), user: User = Depends(current_account)):
    target = db.scalar(select(User).where(User.username.ilike(username), User.is_active.is_(True)))
    if target is None:
        raise HTTPException(status_code=404, detail="FoxChat profile not found.")
    return profile_payload(db, target)

async def save_profile_image(file: UploadFile, db: Session, user: User):
    content_type = (file.content_type or "").lower().split(";")[0]
    if content_type not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        raise HTTPException(status_code=415, detail="Choose a JPG, PNG, WebP or GIF image.")
    data = await file.read(MAX_PROFILE_IMAGE_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The selected image is empty.")
    if len(data) > MAX_PROFILE_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Profile images must be 5 MB or smaller.")
    valid_signature = (
        (content_type == "image/jpeg" and data.startswith(b"\\xff\\xd8\\xff")) or
        (content_type == "image/png" and data.startswith(b"\\x89PNG\\r\\n\\x1a\\n")) or
        (content_type == "image/gif" and data.startswith((b"GIF87a", b"GIF89a"))) or
        (content_type == "image/webp" and len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )
    if not valid_signature:
        raise HTTPException(status_code=415, detail="The file content does not match a supported image format.")
    asset = MediaAsset(owner_id=user.id, filename=(file.filename or "profile-image")[:180],
                       content_type=content_type, size_bytes=len(data), data=data)
    db.add(asset)
    db.flush()
    return asset

@router.post("/profile/{image_kind}", status_code=201)
async def update_profile_image(image_kind: str, file: UploadFile = File(...),
                               db: Session = Depends(get_db), user: User = Depends(current_account)):
    if image_kind not in ("avatar", "banner"):
        raise HTTPException(status_code=404, detail="Profile image type not found.")
    asset = await save_profile_image(file, db, user)
    profile = db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    field = "avatar_media_id" if image_kind == "avatar" else "banner_media_id"
    old_id = getattr(profile, field)
    setattr(profile, field, asset.id)
    db.flush()
    if old_id and old_id != asset.id:
        old_asset = db.get(MediaAsset, old_id)
        if old_asset is not None and old_asset.owner_id == user.id:
            db.delete(old_asset)
    db.commit()
    return {"updated": True, **profile_payload(db, user)}

@router.delete("/profile/{image_kind}")
def delete_profile_image(image_kind: str, db: Session = Depends(get_db), user: User = Depends(current_account)):
    if image_kind not in ("avatar", "banner"):
        raise HTTPException(status_code=404, detail="Profile image type not found.")
    profile = db.get(UserProfile, user.id)
    if profile is None:
        return {"deleted": True, **profile_payload(db, user)}
    field = "avatar_media_id" if image_kind == "avatar" else "banner_media_id"
    old_id = getattr(profile, field)
    setattr(profile, field, None)
    if old_id:
        old_asset = db.get(MediaAsset, old_id)
        if old_asset is not None and old_asset.owner_id == user.id:
            db.delete(old_asset)
    db.commit()
    return {"deleted": True, **profile_payload(db, user)}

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

@router.post("/chat/groups", status_code=201)
def create_group(payload: GroupConversationInput, db: Session = Depends(get_db),
                 user: User = Depends(current_account)):
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Group name cannot be empty.")
    wanted = list(dict.fromkeys(name.strip().lower() for name in payload.usernames if name.strip()))
    if user.username.lower() in wanted:
        wanted.remove(user.username.lower())
    if not wanted:
        raise HTTPException(status_code=400, detail="A group needs at least one other member.")
    users = db.scalars(select(User).where(User.is_active.is_(True))).all()
    by_name = {item.username.lower(): item for item in users}
    missing = [name for name in wanted if name not in by_name]
    if missing:
        raise HTTPException(status_code=404, detail="FoxChat account not found: " + ", ".join(missing))
    conv = Conversation(is_group=True, title=title)
    db.add(conv)
    db.flush()
    db.add(ConversationMember(conversation_id=conv.id, user_id=user.id))
    db.add_all([ConversationMember(conversation_id=conv.id, user_id=by_name[name].id) for name in wanted])
    db.commit()
    return {"id": conv.id, "created": True, "title": title,
            "members": [user.username] + [by_name[name].username for name in wanted]}


@router.post("/chat/conversations/{conversation_id}/members", status_code=201)
def add_group_member(conversation_id: int, payload: AddGroupMemberInput,
                     db: Session = Depends(get_db), user: User = Depends(current_account)):
    conv = member_conversation(db, conversation_id, user.id)
    if not conv.is_group:
        raise HTTPException(status_code=400, detail="Members can only be added to group chats.")
    username = payload.username.strip().lower()
    users = db.scalars(select(User).where(User.is_active.is_(True))).all()
    target = next((item for item in users if item.username.lower() == username), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Active FoxChat account not found.")
    existing = db.scalar(select(ConversationMember).where(
        ConversationMember.conversation_id == conversation_id,
        ConversationMember.user_id == target.id))
    if existing:
        raise HTTPException(status_code=409, detail="This account is already in the group.")
    count = len(db.scalars(select(ConversationMember).where(
        ConversationMember.conversation_id == conversation_id)).all())
    if count >= 50:
        raise HTTPException(status_code=400, detail="Groups can have up to 50 members.")
    db.add(ConversationMember(conversation_id=conversation_id, user_id=target.id))
    db.commit()
    return {"added": True, "username": target.username, "member_count": count + 1}


@router.get("/chat/conversations/{conversation_id}/messages")
def list_messages(conversation_id: int, before_id: int | None = None, limit: int = Query(50, ge=1, le=100),
                  db: Session = Depends(get_db), user: User = Depends(current_account)):
    member_conversation(db, conversation_id, user.id)
    query = select(Message).where(Message.conversation_id == conversation_id)
    if before_id:
        query = query.where(Message.id < before_id)
    rows = db.scalars(query.order_by(Message.id.desc()).limit(limit)).all()
    rows.reverse()
    result = []
    for m in rows:
        sender = db.get(User, m.sender_id)
        attachment = db.scalar(select(MessageMedia).where(MessageMedia.message_id == m.id))
        result.append({"id": m.id, "sender": sender.username if sender else "unknown", "body": m.body,
                       "created_at": m.created_at, "edited_at": m.edited_at,
                       "media_id": attachment.media_id if attachment else None,
                       "media_type": attachment.kind if attachment else None,
                        "is_mine": m.sender_id == user.id})
    return result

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

@router.patch("/chat/conversations/{conversation_id}/messages/{message_id}")
def edit_message(conversation_id: int, message_id: int, payload: MessageEditInput,
                 db: Session = Depends(get_db), user: User = Depends(current_account)):
    member_conversation(db, conversation_id, user.id)
    message = db.get(Message, message_id)
    if message is None or message.conversation_id != conversation_id:
        raise HTTPException(status_code=404, detail="Message not found.")
    if message.sender_id != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own messages.")
    if message.message_type != "text":
        raise HTTPException(status_code=400, detail="Only text messages can be edited.")
    body = payload.body.strip()
    if not body:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    message.body = body
    message.edited_at = utc_now()
    db.commit()
    return {"id": message.id, "body": message.body, "edited_at": message.edited_at}


@router.delete("/chat/conversations/{conversation_id}/messages/{message_id}")
def delete_message(conversation_id: int, message_id: int,
                   db: Session = Depends(get_db), user: User = Depends(current_account)):
    member_conversation(db, conversation_id, user.id)
    message = db.get(Message, message_id)
    if message is None or message.conversation_id != conversation_id:
        raise HTTPException(status_code=404, detail="Message not found.")
    if message.sender_id != user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own messages.")
    attachment = db.scalar(select(MessageMedia).where(MessageMedia.message_id == message.id))
    if attachment:
        asset = db.get(MediaAsset, attachment.media_id)
        db.delete(attachment)
        db.flush()
        if asset is not None and asset.owner_id == user.id:
            db.delete(asset)
    db.delete(message)
    db.commit()
    return {"deleted": True, "id": message_id}


@router.post("/chat/conversations/{conversation_id}/messages/media", status_code=201)
async def send_media_message(conversation_id: int, file: UploadFile = File(...),
                             kind: str = Form(...), db: Session = Depends(get_db),
                             user: User = Depends(current_account)):
    member_conversation(db, conversation_id, user.id)
    if kind not in ("audio", "video", "image"):
        raise HTTPException(status_code=400, detail="Unsupported attachment type.")
    asset = await save_upload(file, kind, db, user)
    label = {"audio": "پیام صوتی", "video": "ویدئو", "image": "تصویر"}[kind]
    message = Message(conversation_id=conversation_id, sender_id=user.id, body=label, message_type=kind)
    db.add(message)
    db.flush()
    db.add(MessageMedia(message_id=message.id, media_id=asset.id, kind=kind))
    db.commit()
    db.refresh(message)
    return {"id": message.id, "sender": user.username, "body": label, "media_id": asset.id,
            "media_type": kind, "created_at": message.created_at}

async def save_upload(file: UploadFile, kind: str, db: Session, user: User):
    content_type = (file.content_type or "").lower().split(";")[0]
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="این نوع فایل پشتیبانی نمی‌شود.")
    if kind == "video" and not content_type.startswith("video/"):
        raise HTTPException(status_code=415, detail="لطفاً یک فایل ویدئویی انتخاب کن.")
    if kind == "audio" and not content_type.startswith("audio/"):
        raise HTTPException(status_code=415, detail="لطفاً یک فایل صوتی انتخاب کن.")
    if kind == "image" and not content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="لطفاً یک تصویر انتخاب کن.")
    limit = MAX_VIDEO_BYTES if kind == "video" else MAX_AUDIO_BYTES if kind == "audio" else MAX_IMAGE_BYTES
    data = await file.read(limit + 1)
    if not data:
        raise HTTPException(status_code=400, detail="فایل خالی است.")
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"حجم فایل بیشتر از حد مجاز است (حداکثر {limit // (1024*1024)} مگابایت).")
    asset = MediaAsset(owner_id=user.id, filename=(file.filename or "upload")[:180],
                       content_type=content_type, size_bytes=len(data), data=data)
    db.add(asset)
    db.flush()
    return asset

@router.get("/media/{media_id}")
def get_media(media_id: int, db: Session = Depends(get_db), user: User = Depends(current_account)):
    asset = db.get(MediaAsset, media_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Media not found.")
    allowed = asset.owner_id == user.id
    if not allowed:
        story = db.scalar(select(Story.id).where(Story.media_url == f"foxchat-media:{media_id}", Story.expires_at > datetime.now(timezone.utc)))
        reel = db.scalar(select(Reel.id).where(Reel.video_url == f"foxchat-media:{media_id}"))
        message_access = db.scalar(select(MessageMedia.id).join(Message, Message.id == MessageMedia.message_id)
            .join(ConversationMember, ConversationMember.conversation_id == Message.conversation_id)
            .where(MessageMedia.media_id == media_id, ConversationMember.user_id == user.id))
        profile_access = db.scalar(select(UserProfile.user_id).where(
            (UserProfile.avatar_media_id == media_id) | (UserProfile.banner_media_id == media_id)))
        allowed = bool(story or reel or message_access or profile_access)
    if not allowed:
        raise HTTPException(status_code=403, detail="You cannot access this media.")
    return Response(content=asset.data, media_type=asset.content_type,
                    headers={"Cache-Control": "private, max-age=300", "Content-Disposition": "inline"})

@router.get("/stories")
def list_stories(db: Session = Depends(get_db), user: User = Depends(current_account)):
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(Story).where(Story.expires_at > now).order_by(Story.created_at.desc()).limit(100)).all()
    return [{"id": s.id, "username": db.get(User, s.user_id).username, "caption": s.caption,
             "media_url": s.media_url if s.media_url and not s.media_url.startswith("foxchat-media:") else None,
             "media_id": int(s.media_url.split(":")[1]) if s.media_url and s.media_url.startswith("foxchat-media:") else None,
             "media_type": s.media_type, "created_at": s.created_at, "expires_at": s.expires_at} for s in rows]

@router.post("/stories", status_code=201)
def create_story(payload: StoryInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    story = Story(user_id=user.id, caption=payload.caption,
                  media_url=str(payload.media_url) if payload.media_url else None,
                  media_type=payload.media_type, expires_at=datetime.now(timezone.utc) + timedelta(hours=24))
    db.add(story)
    db.commit()
    db.refresh(story)
    return {"id": story.id, "expires_at": story.expires_at}

@router.post("/stories/upload", status_code=201)
async def create_media_story(file: UploadFile = File(...), caption: str = Form(default=""),
                             kind: str = Form(...), db: Session = Depends(get_db),
                             user: User = Depends(current_account)):
    if kind not in ("image", "video"):
        raise HTTPException(status_code=400, detail="Story media must be an image or video.")
    asset = await save_upload(file, kind, db, user)
    story = Story(user_id=user.id, caption=caption[:500], media_url=f"foxchat-media:{asset.id}",
                  media_type=kind, expires_at=datetime.now(timezone.utc) + timedelta(hours=24))
    db.add(story)
    db.commit()
    db.refresh(story)
    return {"id": story.id, "media_id": asset.id, "expires_at": story.expires_at}

@router.get("/reels")
def list_reels(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
               db: Session = Depends(get_db), user: User = Depends(current_account)):
    rows = db.scalars(select(Reel).order_by(Reel.created_at.desc()).offset(offset).limit(limit)).all()
    return [{"id": r.id, "username": db.get(User, r.user_id).username, "caption": r.caption,
             "video_url": r.video_url if not r.video_url.startswith("foxchat-media:") else None,
             "media_id": int(r.video_url.split(":")[1]) if r.video_url.startswith("foxchat-media:") else None,
             "created_at": r.created_at} for r in rows]

@router.post("/reels", status_code=201)
def create_reel(payload: ReelInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    if not payload.video_url:
        raise HTTPException(status_code=400, detail="Upload a video file or provide a video URL.")
    reel = Reel(user_id=user.id, caption=payload.caption, video_url=str(payload.video_url))
    db.add(reel)
    db.commit()
    db.refresh(reel)
    return {"id": reel.id, "created_at": reel.created_at}

@router.post("/reels/upload", status_code=201)
async def create_reel_upload(file: UploadFile = File(...), caption: str = Form(default=""),
                             db: Session = Depends(get_db), user: User = Depends(current_account)):
    asset = await save_upload(file, "video", db, user)
    reel = Reel(user_id=user.id, caption=caption[:500], video_url=f"foxchat-media:{asset.id}")
    db.add(reel)
    db.commit()
    db.refresh(reel)
    return {"id": reel.id, "media_id": asset.id, "created_at": reel.created_at}

@router.post("/calls", status_code=201)
def start_call(payload: CallInput, db: Session = Depends(get_db), user: User = Depends(current_account)):
    member_conversation(db, payload.conversation_id, user.id)
    members = db.scalars(select(ConversationMember).where(ConversationMember.conversation_id == payload.conversation_id)).all()
    peers = [m.user_id for m in members if m.user_id != user.id]
    if len(peers) != 1:
        raise HTTPException(status_code=400, detail="تماس فعلاً فقط در گفتگوی دونفره پشتیبانی می‌شود.")
    existing = db.scalar(select(CallSession).where(
        CallSession.conversation_id == payload.conversation_id,
        CallSession.status.in_(["ringing", "active"])))
    if existing:
        raise HTTPException(status_code=409, detail="در این گفتگو تماس دیگری در جریان است.")
    call = CallSession(conversation_id=payload.conversation_id, caller_id=user.id,
                       callee_id=peers[0], call_type=payload.call_type, status="ringing")
    db.add(call)
    db.commit()
    db.refresh(call)
    return {"id": call.id, "call_type": call.call_type, "status": call.status, "peer": db.get(User, peers[0]).username}

@router.get("/calls/incoming")
def incoming_calls(db: Session = Depends(get_db), user: User = Depends(current_account)):
    rows = db.scalars(select(CallSession).where(CallSession.callee_id == user.id,
        CallSession.status == "ringing").order_by(CallSession.created_at.desc()).limit(10)).all()
    return [{"id": c.id, "call_type": c.call_type, "caller": db.get(User, c.caller_id).username,
             "conversation_id": c.conversation_id, "created_at": c.created_at} for c in rows]

@router.post("/calls/{call_id}/accept")
def accept_call(call_id: int, db: Session = Depends(get_db), user: User = Depends(current_account)):
    call = get_call_for_user(db, call_id, user.id)
    if call.callee_id != user.id or call.status != "ringing":
        raise HTTPException(status_code=409, detail="This call cannot be accepted.")
    call.status = "active"
    db.commit()
    return {"status": call.status}

@router.get("/calls/{call_id}/signals")
def get_call_signals(call_id: int, after_id: int = Query(0, ge=0),
                     db: Session = Depends(get_db), user: User = Depends(current_account)):
    get_call_for_user(db, call_id, user.id)
    rows = db.scalars(select(CallSignal).where(CallSignal.call_id == call_id,
        CallSignal.id > after_id, CallSignal.sender_id != user.id).order_by(CallSignal.id.asc()).limit(100)).all()
    return [{"id": s.id, "type": s.signal_type, "payload": s.payload} for s in rows]

@router.post("/calls/{call_id}/signals", status_code=201)
def send_call_signal(call_id: int, payload: SignalInput, db: Session = Depends(get_db),
                     user: User = Depends(current_account)):
    call = get_call_for_user(db, call_id, user.id)
    if call.status not in ("ringing", "active") and payload.signal_type != "hangup":
        raise HTTPException(status_code=409, detail="Call is no longer active.")
    signal = CallSignal(call_id=call.id, sender_id=user.id, signal_type=payload.signal_type, payload=payload.payload)
    db.add(signal)
    if payload.signal_type in ("hangup", "reject"):
        call.status = "ended" if payload.signal_type == "hangup" else "rejected"
        call.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(signal)
    return {"id": signal.id}

@router.post("/calls/{call_id}/end")
def end_call(call_id: int, db: Session = Depends(get_db), user: User = Depends(current_account)):
    call = get_call_for_user(db, call_id, user.id)
    call.status = "ended"
    call.ended_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "ended"}
