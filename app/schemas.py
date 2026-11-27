from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SummaryLength = Literal["short", "medium", "detailed"]


class HealthResponse(BaseModel):
    status: str
    database: str


class SummarizeTextRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Text content to summarize.")
    length: SummaryLength = Field(
        default="medium",
        description="Desired summary length: short, medium, or detailed.",
    )
    focus: str | None = Field(
        default=None,
        description="Optional topic or aspect to emphasize in the summary.",
    )


class SummarizeResponse(BaseModel):
    summary: str
    model: str
    filename: str | None = None
    pages: int | None = None


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    created_at: datetime
    chunk_count: int = 0


class DocumentUploadResponse(BaseModel):
    document: DocumentSummary
    pages_processed: int
    chunks_created: int
    message: str


class DocumentListResponse(BaseModel):
    documents: list[DocumentSummary]
    total: int


class DocumentDetailResponse(DocumentSummary):
    pages: list[int]


class DeleteDocumentResponse(BaseModel):
    deleted_id: int
    filename: str
    message: str


class AskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Natural-language question to answer from uploaded PDFs.",
    )
    document_id: int | None = Field(
        default=None,
        ge=1,
        description="Optional document ID to restrict retrieval to a single PDF.",
    )
    top_k: int | None = Field(
        default=None,
        ge=1,
        le=20,
        description="Optional number of top matching chunks to retrieve.",
    )


class SourceReference(BaseModel):
    document_id: int
    filename: str
    page_number: int
    score: float
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceReference]
    model: str

