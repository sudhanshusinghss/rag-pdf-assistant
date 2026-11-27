from fastapi import HTTPException, UploadFile, status

from app.config import settings


async def read_validated_pdf(file: UploadFile) -> tuple[str, bytes]:
    """Validate uploaded PDF metadata, emptiness, and max file size."""
    filename = file.filename or "document.pdf"
    is_pdf = filename.lower().endswith(".pdf") or file.content_type == "application/pdf"
    if not is_pdf:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported.",
        )

    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(pdf_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"PDF exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    return filename, pdf_bytes

