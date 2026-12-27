from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agents.llm_provider import configure_langsmith_env

# Ensure LangSmith environment variables are populated before LangGraph routers initialize
configure_langsmith_env()

from app.api.v1 import (
    agents,
    auth,
    calls,
    customers,
    dashboard,
    handoffs,
    knowledge_base,
    observability,
    schedule,
    settings as settings_router,
    test_cases,
    visits,
    waiting_list,
)
from app.core.config import get_settings
from app.db.models import User
from app.db.mongo import mongo_store
from app.db.postgres import Base, SessionLocal, engine
from app.services.seed import reset_and_seed

logger = logging.getLogger("fixora")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    mongo_store.connect()
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            reset_and_seed(db, include_mongo=True)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="Fixora AI-Powered Home Appliance Repair Operations Backend",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.VERCEL_PREVIEW_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal error occurred."},
        )

    @app.get("/health", tags=["Health"])
    def health():
        return {
            "status": "ok",
            "service": "fixora-api",
            "timezone": settings.APP_TIMEZONE,
            "service_date": settings.get_service_date().isoformat(),
            "mongo_mode": mongo_store.mode,
        }

    prefix = "/api/v1"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(customers.router, prefix=prefix)
    app.include_router(visits.router, prefix=prefix)
    app.include_router(calls.router, prefix=prefix)
    app.include_router(agents.router, prefix=prefix)
    app.include_router(schedule.router, prefix=prefix)
    app.include_router(waiting_list.router, prefix=prefix)
    app.include_router(handoffs.router, prefix=prefix)
    app.include_router(knowledge_base.router, prefix=prefix)
    app.include_router(settings_router.router, prefix=prefix)
    app.include_router(test_cases.router, prefix=prefix)
    app.include_router(observability.router, prefix=prefix)

    return app


app = create_app()

