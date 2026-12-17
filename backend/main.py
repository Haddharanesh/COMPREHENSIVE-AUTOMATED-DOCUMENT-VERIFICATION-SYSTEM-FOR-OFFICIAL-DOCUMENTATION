"""AI-Assisted Document Analysis API entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, dashboard, documents, health
from app.core.config import settings
from app.core.database import Base, engine
from app.core.logging_config import setup_logging


@asynccontextmanager
async def lifespan(_app: FastAPI):
    setup_logging()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Document Analysis & Forgery Detection API",
    description=(
        "Preliminary AI-assisted screening for Aadhaar, PAN, and Driving License "
        "documents. Does not officially verify government-issued documents."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api", tags=["Health"])
app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(documents.router, prefix="/api/documents", tags=["Documents"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])


@app.get("/")
def root():
    return {
        "service": "Document Analysis API",
        "status": "running",
        "disclaimer": (
            "This system provides preliminary AI-assisted screening and does not "
            "officially verify government-issued documents."
        ),
    }
