from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from bson import ObjectId


class DocumentStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


ACTIVE_STATUSES = [DocumentStatus.QUEUED, DocumentStatus.PROCESSING]


def new_document(
    user_id: str,
    title: str,
    content: str,
    content_hash: str,
) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "_id": ObjectId(),
        "user_id": user_id,
        "title": title,
        "content": content,
        "content_hash": content_hash,
        "status": DocumentStatus.QUEUED,
        "retry_count": 0,
        "summary": None,
        "error_message": None,
        "created_at": now,
        "updated_at": now,
    }


def doc_id_str(doc: dict) -> str:
    return str(doc["_id"])


def serialize_document(doc: dict) -> dict:
    result = {k: v for k, v in doc.items()}
    result["document_id"] = str(result.pop("_id"))
    # Ensure datetimes are ISO strings (Motor may return datetime objects)
    for field in ("created_at", "updated_at"):
        if isinstance(result.get(field), datetime):
            result[field] = result[field].isoformat()
    return result
