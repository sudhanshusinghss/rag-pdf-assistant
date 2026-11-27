import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Document, DocumentChunk
from app.services.chunk_service import chunk_pages
from app.services.gemini_service import embed_query, embed_texts, generate_rag_answer
from app.services.pdf_service import extract_pages_from_pdf

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Matched document chunk paired with document metadata and cosine similarity."""

    document_id: int
    filename: str
    page_number: int
    content: str
    score: float


def save_uploaded_pdf(filename: str, pdf_bytes: bytes) -> Path:
    """Persist an uploaded PDF under settings.documents_dir with a unique prefix."""
    safe_name = Path(filename).name or "document.pdf"
    target_dir = Path(settings.documents_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{uuid4().hex}_{safe_name}"
    target_path.write_bytes(pdf_bytes)
    return target_path


async def ingest_pdf(
    db: Session,
    *,
    filename: str,
    pdf_bytes: bytes,
) -> tuple[Document, int, int]:
    """Extract pages, chunk text, generate embeddings, and store in PostgreSQL."""
    pages, total_pages = extract_pages_from_pdf(pdf_bytes)
    chunks = chunk_pages(pages)
    if not chunks:
        raise ValueError("No text chunks could be generated from the PDF.")

    embeddings = await embed_texts(
        [chunk.content for chunk in chunks],
        task_type="RETRIEVAL_DOCUMENT",
    )

    clean_filename = Path(filename).name or "document.pdf"
    saved_path = save_uploaded_pdf(clean_filename, pdf_bytes)

    try:
        document = Document(filename=clean_filename)
        db.add(document)
        db.flush()

        chunk_rows = [
            DocumentChunk(
                document_id=document.id,
                content=chunk.content,
                page_number=chunk.page_number,
                embedding=vector,
            )
            for chunk, vector in zip(chunks, embeddings, strict=True)
        ]
        db.add_all(chunk_rows)
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        if saved_path.exists():
            saved_path.unlink(missing_ok=True)
        raise

    logger.info(
        "Ingested PDF id=%s filename=%s pages=%s chunks=%s",
        document.id,
        clean_filename,
        total_pages,
        len(chunk_rows),
    )
    return document, total_pages, len(chunk_rows)


def search_similar_chunks(
    db: Session,
    *,
    query_embedding: list[float],
    top_k: int | None = None,
    document_id: int | None = None,
) -> list[RetrievedChunk]:
    """Search pgvector for the most semantically similar document chunks."""
    limit = settings.retrieval_top_k if top_k is None else top_k
    distance_expr = DocumentChunk.embedding.cosine_distance(query_embedding)

    stmt = (
        select(DocumentChunk, Document.filename, distance_expr.label("distance"))
        .join(Document, DocumentChunk.document_id == Document.id)
        .order_by(distance_expr.asc())
        .limit(limit)
    )
    if document_id is not None:
        stmt = stmt.where(DocumentChunk.document_id == document_id)

    rows = db.execute(stmt).all()
    results: list[RetrievedChunk] = []
    for chunk, filename, distance in rows:
        similarity = max(0.0, min(1.0, 1.0 - float(distance)))
        results.append(
            RetrievedChunk(
                document_id=chunk.document_id,
                filename=filename,
                page_number=chunk.page_number,
                content=chunk.content,
                score=round(similarity, 4),
            )
        )
    return results


async def answer_question(
    db: Session,
    *,
    question: str,
    document_id: int | None = None,
    top_k: int | None = None,
) -> tuple[str, list[RetrievedChunk]]:
    """Embed question, retrieve top-k chunks via pgvector, and generate answer."""
    if document_id is not None:
        exists = db.get(Document, document_id)
        if exists is None:
            raise LookupError(f"Document with id {document_id} was not found.")

    query_embedding = await embed_query(question)
    chunks = search_similar_chunks(
        db,
        query_embedding=query_embedding,
        top_k=top_k,
        document_id=document_id,
    )
    if not chunks:
        return (
            "No indexed document content is available to answer this question.",
            [],
        )

    context_blocks = [
        {
            "document_id": item.document_id,
            "filename": item.filename,
            "page_number": item.page_number,
            "content": item.content,
        }
        for item in chunks
    ]
    answer = await generate_rag_answer(question, context_blocks)
    return answer, chunks


def list_documents(db: Session) -> list[tuple[Document, int]]:
    """Return all documents ordered newest-first alongside their chunk counts."""
    stmt = (
        select(Document, func.count(DocumentChunk.id).label("chunk_count"))
        .outerjoin(DocumentChunk, Document.id == DocumentChunk.document_id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc(), Document.id.desc())
    )
    return [(doc, int(count)) for doc, count in db.execute(stmt).all()]


def get_document_detail(db: Session, document_id: int) -> tuple[Document, int, list[int]]:
    """Return document metadata, chunk count, and sorted distinct page numbers."""
    document = db.get(Document, document_id)
    if document is None:
        raise LookupError(f"Document with id {document_id} was not found.")

    page_rows = db.execute(
        select(DocumentChunk.page_number)
        .where(DocumentChunk.document_id == document_id)
        .distinct()
        .order_by(DocumentChunk.page_number.asc())
    ).scalars().all()

    chunk_count = db.execute(
        select(func.count(DocumentChunk.id)).where(
            DocumentChunk.document_id == document_id
        )
    ).scalar_one()

    return document, int(chunk_count), list(page_rows)


def delete_document(db: Session, document_id: int) -> Document:
    """Delete a document and its cascading chunks from PostgreSQL."""
    document = db.get(Document, document_id)
    if document is None:
        raise LookupError(f"Document with id {document_id} was not found.")

    db.delete(document)
    db.commit()
    return document

