from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.databases import router as databases_router
from app.api.datasets import router as datasets_router
from app.api.evaluations import router as evaluations_router
from app.api.models import router as models_router
from app.api.playground import router as playground_router
from app.api.reports import router as reports_router
from app.api.settings import router as settings_router
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.seed import seed_database

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        with SessionLocal() as db:
            seed_database(db)
    except Exception as exc:
        logger.warning("Startup seed skipped or failed: %s", exc)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(databases_router)
app.include_router(datasets_router)
app.include_router(evaluations_router)
app.include_router(models_router)
app.include_router(playground_router)
app.include_router(reports_router)
app.include_router(settings_router)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": settings.APP_NAME}
