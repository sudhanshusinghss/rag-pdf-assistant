from dataclasses import dataclass

import pymupdf


@dataclass(frozen=True, slots=True)
class PageText:
    """Extracted text content paired with its 1-based PDF page number."""

    page_number: int
    text: str


def extract_pages_from_pdf(pdf_bytes: bytes) -> tuple[list[PageText], int]:
    """Extract non-empty page texts and total page count from PDF bytes."""
    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty.")

    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            total_pages = len(doc)
            pages = [
                PageText(page_number=index, text=page_text)
                for index, page in enumerate(doc, start=1)
                if (page_text := page.get_text("text").strip())
            ]
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Invalid or unreadable PDF file: {exc}") from exc

    if not pages:
        raise ValueError("No extractable text found in the PDF.")
    return pages, total_pages


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[str, int]:
    """Extract concatenated document text and total page count from PDF bytes."""
    pages, total_pages = extract_pages_from_pdf(pdf_bytes)
    full_text = "\n\n".join(page.text for page in pages)
    return full_text, total_pages

