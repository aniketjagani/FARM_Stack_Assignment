import hashlib
import logging
from typing import Union

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, HTTPException, status

from app.database import get_collection
from app.models.document import (
    CachedDocumentResponse,
    DocumentCreateRequest,
    DocumentStatusResponse,
    DocumentSubmitResponse,
)
from app.schemas.document import DocumentStatus, new_document, serialize_document
from app.services.cache import get_cached_summary
from app.services.rate_limiter import increment_active_count, is_rate_limited
from app.worker import enqueue_document

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])



@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=Union[DocumentSubmitResponse, CachedDocumentResponse],
    summary="Submit a document for processing",
)
async def submit_document(
    payload: DocumentCreateRequest,
) -> Union[DocumentSubmitResponse, CachedDocumentResponse]:

    content_hash = hashlib.sha256(payload.content.encode("utf-8")).hexdigest()

    cached_summary = await get_cached_summary(content_hash)
    if cached_summary is not None:
        logger.info(
            "Cache HIT for user=%s content_hash=%s", payload.user_id, content_hash[:12]
        )
        return CachedDocumentResponse(summary=cached_summary)

    if await is_rate_limited(payload.user_id):
        logger.warning(
            "Rate limit exceeded for user=%s", payload.user_id
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait for existing documents to finish.",
        )

    collection = get_collection("documents")
    doc = new_document(
        user_id=payload.user_id,
        title=payload.title,
        content=payload.content,
        content_hash=content_hash,
    )
    await collection.insert_one(doc)
    document_id = str(doc["_id"])

    logger.info(
        "Document created: id=%s user=%s title=%r", document_id, payload.user_id, payload.title
    )

    await increment_active_count(payload.user_id)

    await enqueue_document(document_id)

    return DocumentSubmitResponse(
        document_id=document_id,
        status=DocumentStatus.QUEUED,
    )



@router.get(
    "/{document_id}",
    response_model=DocumentStatusResponse,
    summary="Get document status and result",
)
async def get_document(document_id: str) -> DocumentStatusResponse:
    try:
        oid = ObjectId(document_id)
    except InvalidId:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )

    collection = get_collection("documents")
    doc = await collection.find_one({"_id": oid})

    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )

    serialized = serialize_document(doc)
    return DocumentStatusResponse(**serialized)
