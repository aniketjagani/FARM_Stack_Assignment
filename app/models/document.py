from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.document import DocumentStatus


class DocumentCreateRequest(BaseModel):

    user_id: str = Field(..., min_length=1, max_length=128, description="ID of the submitting user")
    title: str = Field(..., min_length=1, max_length=256, description="Document title")
    content: str = Field(..., min_length=1, description="Full document text to be summarised")

    @field_validator("user_id", "title", "content", mode="before")
    @classmethod
    def strip_whitespace(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        return v

    @field_validator("user_id", "title", "content")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v:
            raise ValueError("Field must not be blank after stripping whitespace.")
        return v


class DocumentSubmitResponse(BaseModel):

    document_id: str
    status: DocumentStatus
    message: str = "Document queued for processing."


class DocumentStatusResponse(BaseModel):

    document_id: str
    user_id: str
    title: str
    status: DocumentStatus
    summary: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    created_at: datetime
    updated_at: datetime


class CachedDocumentResponse(BaseModel):

    document_id: Optional[str] = None
    status: DocumentStatus = DocumentStatus.COMPLETED
    summary: str
    message: str = "Result returned from cache (identical content previously processed)."


class DocumentListItem(BaseModel):

    document_id: str
    title: str
    status: DocumentStatus
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):

    user_id: str
    total: int
    page: int
    page_size: int
    items: List[DocumentListItem]
