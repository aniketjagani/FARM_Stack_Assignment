import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.database import get_db
from app.redis_client import is_redis_available

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    summary="Service health check",
    description="Checks MongoDB and Redis connectivity. Returns 200 if healthy, 503 if degraded.",
)
async def health_check():
    status = {"mongo": "ok", "redis": "ok", "status": "ok"}
    http_status = 200

    try:
        db = get_db()
        await db.command("ping")
    except Exception as exc:
        logger.error("MongoDB health check failed: %s", exc)
        status["mongo"] = f"error: {exc}"
        status["status"] = "degraded"
        http_status = 503

    redis_ok = await is_redis_available()
    if not redis_ok:
        logger.error("Redis health check failed: ping returned False or timed out.")
        status["redis"] = "error: ping failed"
        status["status"] = "degraded"
        http_status = 503

    return JSONResponse(content=status, status_code=http_status)
