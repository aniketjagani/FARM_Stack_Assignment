import logging
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import settings

logger = logging.getLogger(__name__)

_client: Optional[AsyncIOMotorClient] = None


async def connect_db() -> None:
    global _client
    logger.info("Connecting to MongoDB at %s", settings.mongodb_url)
    _client = AsyncIOMotorClient(settings.mongodb_url)
    await _ensure_indexes()
    logger.info("MongoDB connection established.")


async def close_db() -> None:
    global _client
    if _client:
        _client.close()
        _client = None
        logger.info("MongoDB connection closed.")


def get_db() -> AsyncIOMotorDatabase:
    if _client is None:
        raise RuntimeError("Database client is not initialised. Call connect_db() first.")
    return _client[settings.mongodb_db_name]


def get_collection(name: str):
    return get_db()[name]


async def _ensure_indexes() -> None:
    from pymongo import ASCENDING, IndexModel

    db = get_db()
    collection = db["documents"]

    indexes = [
        IndexModel([("user_id", ASCENDING)], name="idx_user_id"),
        IndexModel(
            [("user_id", ASCENDING), ("status", ASCENDING)],
            name="idx_user_status",
        ),
        IndexModel([("content_hash", ASCENDING)], name="idx_content_hash"),
        IndexModel([("status", ASCENDING)], name="idx_status"),
    ]

    await collection.create_indexes(indexes)
    logger.info("MongoDB indexes ensured.")
