import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, status

from app.database import get_collection
from app.models.document import DocumentListItem, DocumentListResponse
from app.schemas.document import DocumentStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users", tags=["Users"])

_MAX_PAGE_SIZE = 100


@router.get(
    "/{user_id}/documents",
    response_model=DocumentListResponse,
    summary="List documents for a user",
)
async def list_user_documents(
    user_id: str,
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=10, ge=1, le=_MAX_PAGE_SIZE, description="Items per page"),
    status: Optional[DocumentStatus] = Query(
        default=None, description="Filter by processing status"
    ),
) -> DocumentListResponse:
    collection = get_collection("documents")

    query: dict = {"user_id": user_id}
    if status is not None:
        query["status"] = status.value

    total = await collection.count_documents(query)

    skip = (page - 1) * page_size
    cursor = (
        collection.find(
            query,
            projection={"_id": 1, "title": 1, "status": 1, "created_at": 1, "updated_at": 1},
        )
        .sort("created_at", -1)  # newest first
        .skip(skip)
        .limit(page_size)
    )

    items: List[DocumentListItem] = []
    async for doc in cursor:
        items.append(
            DocumentListItem(
                document_id=str(doc["_id"]),
                title=doc["title"],
                status=doc["status"],
                created_at=doc["created_at"],
                updated_at=doc["updated_at"],
            )
        )

    logger.debug(
        "Listed documents: user=%s page=%d page_size=%d total=%d status=%s",
        user_id,
        page,
        page_size,
        total,
        status,
    )

    return DocumentListResponse(
        user_id=user_id,
        total=total,
        page=page,
        page_size=page_size,
        items=items,
    )
