"""FastAPI application entrypoint for Talent Market Scout Agent."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings
from app.db.database import init_db
from app.logging_config import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    init_db()
    logger.info("Talent Market Scout API started (provider=%s, llm_configured=%s)", settings.llm_provider, settings.llm_configured)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Talent Market Scout Agent API",
        description=(
            "Multi-agent LangGraph system for discovering, extracting, analysing, "
            "and reporting job market intelligence."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
