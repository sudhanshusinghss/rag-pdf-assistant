from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas import AskRequest, AskResponse, SourceReference
from app.services import rag_service

router = APIRouter(tags=["RAG Q&A"])

_MAX_EXCERPT_CHARS = 240


@router.post("/ask", response_model=AskResponse)
async def ask_question_endpoint(
    payload: AskRequest,
    db: Session = Depends(get_db),
) -> AskResponse:
    """Answer a question grounded in uploaded PDF chunks retrieved via pgvector."""
    try:
        answer, chunks = await rag_service.answer_question(
            db,
            question=payload.question,
            document_id=payload.document_id,
            top_k=payload.top_k,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to answer question: {exc}",
        ) from exc

    sources = [
        SourceReference(
            document_id=chunk.document_id,
            filename=chunk.filename,
            page_number=chunk.page_number,
            score=chunk.score,
            excerpt=(
                chunk.content[:_MAX_EXCERPT_CHARS].rstrip() + "..."
                if len(chunk.content) > _MAX_EXCERPT_CHARS
                else chunk.content
            ),
        )
        for chunk in chunks
    ]

    return AskResponse(
        answer=answer,
        sources=sources,
        model=settings.gemini_chat_model,
    )

