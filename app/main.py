import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import close_db, connect_db
from app.redis_client import close_redis, connect_redis
from app.routers import documents, health, users
from app.worker import start_workers, stop_workers


def _configure_logging() -> None:
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
        stream=sys.stdout,
    )


_configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Document Insights API...")

    await connect_db()
    await connect_redis()
    await start_workers()

    logger.info("Application ready.")
    yield

    logger.info("Shutting down Document Insights API...")
    await stop_workers()
    await close_redis()
    await close_db()
    logger.info("Shutdown complete.")



def create_app() -> FastAPI:
    app = FastAPI(
        title="Document Insights API",
        description=(
            "Accepts document text, processes it asynchronously (simulated AI summarisation), "
            "and returns structured summaries. Supports per-user rate limiting and content-based caching."
        ),
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS - permissive for dev
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )


    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.error("Unhandled exception on %s %s: %s", request.method, request.url, exc, exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal error occurred. Please try again later."},
        )


    app.include_router(health.router)
    app.include_router(documents.router)
    app.include_router(users.router)

    return app


app = create_app()
