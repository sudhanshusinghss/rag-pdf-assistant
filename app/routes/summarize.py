from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.config import settings
from app.routes.validators import read_validated_pdf
from app.schemas import SummarizeResponse, SummarizeTextRequest, SummaryLength
from app.services.llm_service import summarize_pdf, summarize_text

router = APIRouter(prefix="/summarize", tags=["Summarize"])


@router.post("/text", response_model=SummarizeResponse)
async def summarize_text_endpoint(payload: SummarizeTextRequest) -> SummarizeResponse:
    """Summarize raw text provided in the request body."""
    try:
        summary = await summarize_text(
            payload.text,
            length=payload.length,
            focus=payload.focus,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to generate summary: {exc}",
        ) from exc

    return SummarizeResponse(
        summary=summary,
        model=settings.gemini_chat_model,
    )


@router.post("/pdf", response_model=SummarizeResponse)
async def summarize_pdf_endpoint(
    file: Annotated[UploadFile, File(description="PDF document to summarize.")],
    length: Annotated[SummaryLength, Form()] = "medium",
    focus: Annotated[str | None, Form()] = None,
) -> SummarizeResponse:
    """Extract text from an uploaded PDF file and return a summary."""
    filename, pdf_bytes = await read_validated_pdf(file)
    try:
        summary, pages = await summarize_pdf(
            pdf_bytes,
            length=length,
            focus=focus,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to summarize PDF: {exc}",
        ) from exc

    return SummarizeResponse(
        summary=summary,
        model=settings.gemini_chat_model,
        filename=filename,
        pages=pages,
    )
