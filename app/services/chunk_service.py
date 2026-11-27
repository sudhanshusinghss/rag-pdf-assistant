from dataclasses import dataclass

from app.config import settings
from app.services.pdf_service import PageText


@dataclass(frozen=True, slots=True)
class TextChunk:
    """A text chunk linked to its source PDF page number and sequence index."""

    content: str
    page_number: int
    chunk_index: int


def chunk_text(
    text: str,
    *,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    """Split text into word-based chunks with configurable overlap."""
    size = settings.chunk_size_words if chunk_size is None else chunk_size
    ov = settings.chunk_overlap_words if overlap is None else overlap

    if size <= 0:
        raise ValueError("chunk_size must be greater than 0.")
    if ov < 0 or ov >= size:
        raise ValueError("overlap must be >= 0 and less than chunk_size.")

    words = text.split()
    if not words:
        return []

    if len(words) <= size:
        return [" ".join(words)]

    step = size - ov
    chunks: list[str] = []
    for start in range(0, len(words), step):
        end = start + size
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
    return chunks


def chunk_pages(
    pages: list[PageText],
    *,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[TextChunk]:
    """Chunk extracted PDF pages while preserving each chunk's page number."""
    result: list[TextChunk] = []
    chunk_idx = 0

    for page in pages:
        page_chunks = chunk_text(
            page.text,
            chunk_size=chunk_size,
            overlap=overlap,
        )
        for content in page_chunks:
            result.append(
                TextChunk(
                    content=content,
                    page_number=page.page_number,
                    chunk_index=chunk_idx,
                )
            )
            chunk_idx += 1

    return result

