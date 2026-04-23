import logging
from typing import Optional

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)

_redis: Optional[aioredis.Redis] = None


async def connect_redis() -> None:
    global _redis
    logger.info("Connecting to Redis at %s", settings.redis_url)
    _redis = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )
    logger.info("Redis connection pool created.")


async def close_redis() -> None:
    global _redis
    if _redis:
        await _redis.aclose()
        _redis = None
        logger.info("Redis connection closed.")


def get_redis() -> aioredis.Redis:
    if _redis is None:
        raise RuntimeError("Redis client is not initialised. Call connect_redis() first.")
    return _redis


async def is_redis_available() -> bool:
    try:
        client = get_redis()
        return await client.ping()
    except Exception:
        return False
