import asyncio
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient



class _InMemoryCollection:
    def __init__(self):
        self.store: dict = {}

    async def insert_one(self, doc):
        self.store[str(doc["_id"])] = doc
        return MagicMock(inserted_id=doc["_id"])

    async def find_one(self, query, **kwargs):
        if "_id" in query:
            return self.store.get(str(query["_id"]))
        for doc in self.store.values():
            if self._matches(doc, query):
                return doc
        return None

    async def find_one_and_update(self, query, update, return_document=False):
        for key, doc in list(self.store.items()):
            if self._matches(doc, query):
                set_data = update.get("$set", {})
                doc.update(set_data)
                self.store[key] = doc
                return doc
        return None

    async def update_one(self, query, update):
        await self.find_one_and_update(query, update)

    async def count_documents(self, query):
        return sum(1 for doc in self.store.values() if self._matches(doc, query))

    def find(self, query=None, projection=None, **kwargs):
        query = query or {}
        results = [doc for doc in self.store.values() if self._matches(doc, query)]
        return _AsyncCursor(results)

    async def create_indexes(self, indexes):
        pass

    @staticmethod
    def _matches(doc, query):
        for k, v in query.items():
            if k == "_id":
                if str(doc.get("_id")) != str(v):
                    return False
            elif isinstance(v, dict) and "$in" in v:
                if doc.get(k) not in v["$in"]:
                    return False
            elif doc.get(k) != v:
                return False
        return True


class _AsyncCursor:
    def __init__(self, docs):
        self._docs = list(docs)
        self._skip_n = 0
        self._limit_n = None

    def sort(self, *args, **kwargs):
        return self

    def skip(self, n):
        self._skip_n = n
        return self

    def limit(self, n):
        self._limit_n = n
        return self

    def __aiter__(self):
        return self._iter()

    async def _iter(self):
        docs = self._docs[self._skip_n:]
        if self._limit_n is not None:
            docs = docs[: self._limit_n]
        for doc in docs:
            yield doc



class _InMemoryRedis:
    def __init__(self):
        self.store: dict = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, ex=None):
        self.store[key] = value

    async def incr(self, key):
        self.store[key] = int(self.store.get(key, 0)) + 1
        return self.store[key]

    async def decr(self, key):
        val = int(self.store.get(key, 0)) - 1
        self.store[key] = val
        return val

    async def expire(self, key, ttl):
        pass

    async def ping(self):
        return True

    async def aclose(self):
        pass



@pytest.fixture()
def mock_mongo_collection():
    col = _InMemoryCollection()
    return col, col.store


@pytest.fixture()
def mock_redis():
    r = _InMemoryRedis()
    return r, r.store


@pytest_asyncio.fixture()
async def client(mock_mongo_collection, mock_redis) -> AsyncGenerator[AsyncClient, None]:
    col, _ = mock_mongo_collection
    redis, _ = mock_redis

    # Health-check DB mock (needs .command())
    mock_db = MagicMock()
    mock_db.command = AsyncMock(return_value={"ok": 1})

    with (
        patch("app.database.connect_db", new=AsyncMock()),
        patch("app.database.close_db", new=AsyncMock()),
        patch("app.database.get_db", return_value=mock_db),
        patch("app.database.get_collection", return_value=col),
        patch("app.routers.documents.get_collection", return_value=col),
        patch("app.routers.users.get_collection", return_value=col),
        patch("app.worker.get_collection", return_value=col),
        patch("app.services.rate_limiter.get_active_count_from_mongo", new=AsyncMock(return_value=0)),
        patch("app.redis_client.connect_redis", new=AsyncMock()),
        patch("app.redis_client.close_redis", new=AsyncMock()),
        patch("app.redis_client.get_redis", return_value=redis),
        patch("app.redis_client.is_redis_available", new=AsyncMock(return_value=True)),
        patch("app.routers.health.is_redis_available", new=AsyncMock(return_value=True)),
        patch("app.routers.health.get_db", return_value=mock_db),
        patch("app.services.cache.get_redis", return_value=redis),
        patch("app.services.rate_limiter.get_redis", return_value=redis),
        patch("app.worker.start_workers", new=AsyncMock()),
        patch("app.worker.stop_workers", new=AsyncMock()),
        patch("app.routers.documents.enqueue_document", new=AsyncMock()),
    ):
        from app.main import app

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac
