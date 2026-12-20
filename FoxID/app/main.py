import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import Base, engine
from . import models
from .routes import router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="FoxID",
    version="0.2.0",
    description="Username-and-password identity service for Fox projects.",
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("FOXID_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

if "https://videoland.onrender.com" not in allowed_origins:
    allowed_origins.append("https://videoland.onrender.com")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(router)


@app.get("/health", tags=["system"])
def health():
    return {"service": "FoxID", "status": "ok", "version": "0.2.0"}
