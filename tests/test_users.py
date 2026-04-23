import pytest
from bson import ObjectId
from datetime import datetime, timezone

pytestmark = pytest.mark.asyncio


class TestListUserDocuments:
    def _make_doc(self, oid, user_id, title, status="queued"):
        return {
            "_id": oid,
            "user_id": user_id,
            "title": title,
            "content": "Content text",
            "content_hash": "hash123",
            "status": status,
            "retry_count": 0,
            "summary": None,
            "error_message": None,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

    async def test_returns_empty_list_for_unknown_user(self, client):
        response = await client.get("/users/unknown_user/documents")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    async def test_returns_documents_for_user(self, client, mock_mongo_collection):
        collection, store = mock_mongo_collection
        oid1, oid2 = ObjectId(), ObjectId()
        store[str(oid1)] = self._make_doc(oid1, "user_list", "Doc A")
        store[str(oid2)] = self._make_doc(oid2, "user_list", "Doc B", status="completed")
        other_oid = ObjectId()
        store[str(other_oid)] = self._make_doc(other_oid, "other_user", "Doc C")

        response = await client.get("/users/user_list/documents")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        ids = [item["document_id"] for item in data["items"]]
        assert str(oid1) in ids
        assert str(oid2) in ids

