"""FoxID-first OpenID Connect sign-in.

FoxID must expose a standards-compatible OIDC discovery document.
No provider password or access token is stored in the FoxChat database.
"""
import hashlib
import os
from urllib.parse import urlparse

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ExternalIdentity, User

router = APIRouter(prefix="/auth/foxid", tags=["authentication", "FoxID"])

ISSUER = os.getenv("FOXID_ISSUER", "").strip().rstrip("/")
CLIENT_ID = os.getenv("FOXID_CLIENT_ID", "").strip()
CLIENT_SECRET = os.getenv("FOXID_CLIENT_SECRET", "").strip()

oauth = OAuth()
foxid_client = None

if ISSUER and CLIENT_ID and CLIENT_SECRET:
    parsed = urlparse(ISSUER)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise RuntimeError("FOXID_ISSUER must be a valid HTTPS issuer URL")
    if parsed.scheme != "https" and os.getenv("APP_ENV") == "production":
        raise RuntimeError("FoxID issuer must use HTTPS in production")

    foxid_client = oauth.register(
        name="foxid",
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        server_metadata_url=f"{ISSUER}/.well-known/openid-configuration",
        client_kwargs={"scope": "openid profile email"},
    )


def _require_client():
    if foxid_client is None:
        raise HTTPException(
            status_code=503,
            detail="FoxID is not configured. Set FOXID_ISSUER, FOXID_CLIENT_ID, and FOXID_CLIENT_SECRET.",
        )
    return foxid_client


@router.get("/status")
def foxid_status():
    return {"provider": "FoxID", "priority": 1, "configured": foxid_client is not None}


@router.get("/login")
async def foxid_login(request: Request):
    client = _require_client()
    callback = request.url_for("foxid_callback")
    return await client.authorize_redirect(request, callback)


@router.get("/callback", name="foxid_callback")
async def foxid_callback(request: Request, db: Session = Depends(get_db)):
    client = _require_client()
    try:
        token = await client.authorize_access_token(request)
        claims = token.get("userinfo")
        if not claims:
            claims = await client.userinfo(token=token)
    except Exception as exc:
        # Avoid returning provider response bodies or tokens to the browser.
        raise HTTPException(status_code=401, detail="FoxID sign-in could not be verified.") from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(status_code=401, detail="FoxID did not return a valid subject.")

    identity = db.scalar(
        select(ExternalIdentity).where(
            ExternalIdentity.provider == "foxid",
            ExternalIdentity.subject == subject,
        )
    )

    if identity is None:
        # Do not silently merge accounts based on email. A verified FoxID subject
        # gets a new FoxChat account; explicit linking can be added later.
        suffix = hashlib.sha256(subject.encode("utf-8")).hexdigest()[:16]
        username = f"foxid_{suffix}"
        display_name = (
            claims.get("preferred_username")
            or claims.get("name")
            or "FoxChat user"
        )
        user = User(username=username[:32], display_name=str(display_name)[:64])
        db.add(user)
        db.flush()
        identity = ExternalIdentity(
            user_id=user.id,
            provider="foxid",
            subject=subject,
        )
        db.add(identity)
        db.commit()
        db.refresh(user)
    else:
        user = db.get(User, identity.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=403, detail="This FoxChat account is unavailable.")

    request.session.clear()
    request.session["user_id"] = user.id
    request.session["auth_provider"] = "foxid"
    return RedirectResponse(url="/auth/me", status_code=303)


@router.get("/logout")
async def foxid_logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)
