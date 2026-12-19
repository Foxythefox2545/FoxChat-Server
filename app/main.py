"""FoxChat API entry point."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models  # noqa: F401 - register models with SQLAlchemy metadata
from .database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Convenient for the starter project. Production deployments should use migrations.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="FoxChat Server",
    description="Private backend foundation for FoxChat.",
    version="0.1.0",
    lifespan=lifespan,
)

# Keep CORS restricted. Add the real web-client origin when it is deployed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/", tags=["general"])
def root():
    return {"name": "FoxChat Server", "version": "0.1.0", "docs": "/docs"}


@app.get("/health", tags=["general"])
def health():
    return {"status": "ok"}
