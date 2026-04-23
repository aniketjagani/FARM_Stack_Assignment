import logging

from app.config import settings
from app.redis_client import get_redis

logger = logging.getLogger(__name__)

_KEY_PREFIX = "rate"
_KEY_TTL = 3600  # seconds — key expires 1 h after last update


def _key(user_id: str) -> str:
    return f"{_KEY_PREFIX}:{user_id}"


async def get_active_count_from_mongo(user_id: str) -> int:
    from app.database import get_collection
    from app.schemas.document import ACTIVE_STATUSES

    collection = get_collection("documents")
    count = await collection.count_documents(
        {"user_id": user_id, "status": {"$in": [s.value for s in ACTIVE_STATUSES]}}
    )
    return count


async def get_active_count(user_id: str) -> int:
    """Return current active job count for user, preferring Redis."""
    try:
        redis = get_redis()
        value = await redis.get(_key(user_id))
        if value is not None:
            return int(value)
    except Exception as exc:
        logger.warning("Redis unavailable for rate-limit read, falling back to Mongo: %s", exc)

    return await get_active_count_from_mongo(user_id)


async def is_rate_limited(user_id: str) -> bool:
    """Return True if the user has reached the active-job limit."""
    count = await get_active_count(user_id)
    return count >= settings.rate_limit_max_active


async def increment_active_count(user_id: str) -> None:
    try:
        redis = get_redis()
        key = _key(user_id)
        await redis.incr(key)
        await redis.expire(key, _KEY_TTL)
    except Exception as exc:
        logger.warning("Redis unavailable for rate-limit increment: %s", exc)


async def decrement_active_count(user_id: str) -> None:
    try:
        redis = get_redis()
        key = _key(user_id)
        new_val = await redis.decr(key)
        if new_val < 0:  # clamp to 0
            await redis.set(key, 0, ex=_KEY_TTL)
        else:
            await redis.expire(key, _KEY_TTL)
    except Exception as exc:
        logger.warning("Redis unavailable for rate-limit decrement: %s", exc)
