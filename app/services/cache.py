import json
import logging

from app.config import settings
from app.redis_client import get_redis

logger = logging.getLogger(__name__)

_KEY_PREFIX = "cache"


def _key(content_hash: str) -> str:
    return f"{_KEY_PREFIX}:{content_hash}"


async def get_cached_summary(content_hash: str) -> str | None:
    try:
        redis = get_redis()
        value = await redis.get(_key(content_hash))
        if value is not None:
            logger.debug("Cache HIT for hash %s", content_hash[:12])
            return value
        logger.debug("Cache MISS for hash %s", content_hash[:12])
        return None
    except Exception as exc:
        logger.warning("Redis unavailable for cache lookup: %s", exc)
        return None


async def set_cached_summary(content_hash: str, summary: str) -> None:
    try:
        redis = get_redis()
        await redis.set(
            _key(content_hash),
            summary,
            ex=settings.cache_ttl_seconds,
        )
        logger.debug(
            "Cache SET for hash %s (TTL=%ds)", content_hash[:12], settings.cache_ttl_seconds
        )
    except Exception as exc:
        logger.warning("Redis unavailable for cache write: %s", exc)
