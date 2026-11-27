from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.routes.validators import read_validated_pdf
from app.schemas import (
    DeleteDocumentResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentSummary,
    DocumentUploadResponse,
)
from app.services import rag_service

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: Annotated[UploadFile, File(description="PDF document to index for RAG.")],
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    """Upload a PDF, extract pages, chunk text, embed with Gemini, and store in pgvector."""
    filename, pdf_bytes = await read_validated_pdf(file)
    try:
        document, pages_processed, chunks_created = await rag_service.ingest_pdf(
            db,
            filename=filename,
            pdf_bytes=pdf_bytes,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to process and index PDF: {exc}",
        ) from exc

    return DocumentUploadResponse(
        document=DocumentSummary(
            id=document.id,
            filename=document.filename,
            created_at=document.created_at,
            chunk_count=chunks_created,
        ),
        pages_processed=pages_processed,
        chunks_created=chunks_created,
        message="PDF uploaded and indexed successfully.",
    )


@router.get("", response_model=DocumentListResponse)
def list_documents_endpoint(db: Session = Depends(get_db)) -> DocumentListResponse:
    """List all uploaded PDF documents and their chunk counts."""
    items = rag_service.list_documents(db)
    summaries = [
        DocumentSummary(
            id=doc.id,
            filename=doc.filename,
            created_at=doc.created_at,
            chunk_count=chunk_count,
        )
        for doc, chunk_count in items
    ]
    return DocumentListResponse(documents=summaries, total=len(summaries))


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document_endpoint(
    document_id: int,
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    """Get metadata, chunk count, and indexed page numbers for a document."""
    try:
        doc, chunk_count, pages = rag_service.get_document_detail(db, document_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return DocumentDetailResponse(
        id=doc.id,
        filename=doc.filename,
        created_at=doc.created_at,
        chunk_count=chunk_count,
        pages=pages,
    )


@router.delete("/{document_id}", response_model=DeleteDocumentResponse)
def delete_document_endpoint(
    document_id: int,
    db: Session = Depends(get_db),
) -> DeleteDocumentResponse:
    """Delete a document and cascade-delete its stored chunks and embeddings."""
    try:
        doc = rag_service.delete_document(db, document_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return DeleteDocumentResponse(
        deleted_id=doc.id,
        filename=doc.filename,
        message="Document and its chunks deleted successfully.",
    )

