import pytest
from bson import ObjectId
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

pytestmark = pytest.mark.asyncio


class TestSubmitDocument:
    async def test_submit_returns_201_and_document_id(self, client):
        response = await client.post(
            "/documents",
            json={"user_id": "user1", "title": "Test Doc", "content": "Hello world content here."},
        )
        assert response.status_code == 201
        data = response.json()
        assert "document_id" in data
        assert data["status"] == "queued"

    async def test_submit_missing_field_returns_422(self, client):
        response = await client.post(
            "/documents",
            json={"user_id": "user1", "title": "Test Doc"},
        )
        assert response.status_code == 422

    async def test_rate_limit_returns_429(self, client):
        with patch("app.routers.documents.is_rate_limited", new=AsyncMock(return_value=True)):
            response = await client.post(
                "/documents",
                json={"user_id": "user_rl", "title": "Doc", "content": "Some content."},
            )
        assert response.status_code == 429


class TestGetDocument:
    async def test_get_queued_document(self, client, mock_mongo_collection):
        collection, store = mock_mongo_collection
        oid = ObjectId()
        store[str(oid)] = {
            "_id": oid,
            "user_id": "user1",
            "title": "My Doc",
            "content": "Some text",
            "content_hash": "abc123",
            "status": "queued",
            "retry_count": 0,
            "summary": None,
            "error_message": None,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        response = await client.get(f"/documents/{oid}")
        assert response.status_code == 200
        assert response.json()["status"] == "queued"

    async def test_get_nonexistent_document_returns_404(self, client):
        response = await client.get(f"/documents/{ObjectId()}")
        assert response.status_code == 404

