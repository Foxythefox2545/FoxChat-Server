"""FoxChat API entry point."""
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from . import models  # noqa: F401 - register models with SQLAlchemy metadata
from .auth.foxid import router as foxid_router
from .auth.session import router as session_router
from .chat import router as chat_router
from .admin import router as admin_router, reports_router, SystemLog
from .database import Base, engine, SessionLocal


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Convenient for the starter project. Production deployments should use migrations.
    Base.metadata.create_all(bind=engine)
    yield


session_secret = os.getenv("SESSION_SECRET", "")
if os.getenv("APP_ENV", "development") == "production" and len(session_secret) < 32:
    raise RuntimeError("Set SESSION_SECRET to a long random value (at least 32 characters) in production.")

app = FastAPI(
    title="FoxChat Server",
    description="Private backend foundation for FoxChat.",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret or "development-only-change-me",
    same_site="lax",
    https_only=os.getenv("APP_ENV", "development") == "production",
    max_age=60 * 60 * 8,
)

# Keep CORS restricted. Add the exact web-client origin when it is deployed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("CORS_ORIGINS", "https://foxythefox2545.github.io").split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(foxid_router)
app.include_router(session_router)
app.include_router(chat_router)
app.include_router(admin_router)
app.include_router(reports_router)


@app.get("/", tags=["general"])
def root():
    return {"name": "FoxChat Server", "version": "0.2.0", "docs": "/docs"}


@app.get("/health", tags=["general"])
def health():
    return {"status": "ok"}


@app.middleware("http")
async def capture_api_error_logs(request: Request, call_next):
    started = perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        if request.url.path.startswith("/api/"):
            db = SessionLocal()
            try:
                db.add(SystemLog(level="ERROR", method=request.method[:10],
                    path=request.url.path[:300], status_code=500,
                    details=type(exc).__name__[:500], created_at=datetime.now(timezone.utc)))
                db.commit()
            except Exception:
                db.rollback()
            finally:
                db.close()
        raise
    if request.url.path.startswith("/api/") and response.status_code >= 400:
        db = SessionLocal()
        try:
            db.add(SystemLog(level="WARNING" if response.status_code < 500 else "ERROR",
                method=request.method[:10], path=request.url.path[:300],
                status_code=response.status_code,
                details=f"request failed ({(perf_counter() - started) * 1000:.0f} ms)",
                created_at=datetime.now(timezone.utc)))
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()
    return response
