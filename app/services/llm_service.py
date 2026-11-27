from app.schemas import SummaryLength
from app.services.gemini_service import generate_content
from app.services.pdf_service import extract_text_from_pdf

_LENGTH_GUIDANCE: dict[SummaryLength, str] = {
    "short": "Provide a concise 3-5 sentence executive summary.",
    "medium": "Provide a clear, structured summary with key takeaways in bullet points.",
    "detailed": (
        "Provide a comprehensive, well-structured summary covering main themes, "
        "key arguments, important data points, and conclusions."
    ),
}


async def summarize_text(
    text: str,
    *,
    length: SummaryLength = "medium",
    focus: str | None = None,
) -> str:
    """Summarize plain text using the configured Gemini chat model."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Input text cannot be empty.")

    instructions = [
        "You are an expert document analyst. Summarize the provided content accurately "
        "without inventing information.",
        _LENGTH_GUIDANCE[length],
    ]
    if focus and focus.strip():
        instructions.append(f"Pay special attention to: {focus.strip()}")

    return await generate_content(
        cleaned,
        system_instruction=" ".join(instructions),
        temperature=0.2,
    )


async def summarize_pdf(
    pdf_bytes: bytes,
    *,
    length: SummaryLength = "medium",
    focus: str | None = None,
) -> tuple[str, int]:
    """Extract text from a PDF and return its summary and page count."""
    text, page_count = extract_text_from_pdf(pdf_bytes)
    summary = await summarize_text(text, length=length, focus=focus)
    return summary, page_count
