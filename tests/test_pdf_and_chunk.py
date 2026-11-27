import pymupdf
import pytest

from app.services.chunk_service import chunk_pages, chunk_text
from app.services.pdf_service import PageText, extract_pages_from_pdf, extract_text_from_pdf


def _make_pdf_bytes(page_texts: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_extract_pages_preserves_page_numbers_and_skips_blank_pages():
    pdf_bytes = _make_pdf_bytes(
        [
            "Company Employee Handbook",
            "",
            "Employees receive 18 paid leaves annually.",
        ]
    )

    pages, total_pages = extract_pages_from_pdf(pdf_bytes)

    assert total_pages == 3
    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert "Employee Handbook" in pages[0].text
    assert pages[1].page_number == 3
    assert "18 paid leaves" in pages[1].text


def test_extract_text_from_pdf_joins_pages():
    pdf_bytes = _make_pdf_bytes(["First page", "Second page"])
    text, total_pages = extract_text_from_pdf(pdf_bytes)

    assert total_pages == 2
    assert "First page" in text
    assert "Second page" in text


@pytest.mark.parametrize(
    "bad_bytes",
    [b"", b"not a valid pdf"],
)
def test_extract_pages_rejects_empty_or_invalid_pdf(bad_bytes: bytes):
    with pytest.raises(ValueError):
        extract_pages_from_pdf(bad_bytes)


def test_extract_pages_rejects_blank_only_pdf():
    blank_pdf = _make_pdf_bytes(["", "   "])
    with pytest.raises(ValueError, match="No extractable text"):
        extract_pages_from_pdf(blank_pdf)


def test_chunk_text_with_overlap():
    words = [f"w{i}" for i in range(1, 1201)]
    text = " ".join(words)

    chunks = chunk_text(text, chunk_size=500, overlap=50)

    assert len(chunks) == 3
    c1_words = chunks[0].split()
    c2_words = chunks[1].split()
    c3_words = chunks[2].split()
    assert len(c1_words) == 500
    assert len(c2_words) == 500
    assert len(c3_words) == 300
    assert c1_words[-50:] == c2_words[:50]
    assert c2_words[-50:] == c3_words[:50]


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [(0, 0), (-10, 0), (100, -1), (100, 100), (100, 150)],
)
def test_chunk_text_rejects_invalid_params(chunk_size: int, overlap: int):
    with pytest.raises(ValueError):
        chunk_text("hello world", chunk_size=chunk_size, overlap=overlap)


def test_chunk_pages_preserves_page_numbers():
    pages = [
        PageText(page_number=1, text=" ".join(f"p1_{i}" for i in range(60))),
        PageText(page_number=4, text=" ".join(f"p4_{i}" for i in range(20))),
    ]

    chunks = chunk_pages(pages, chunk_size=40, overlap=10)

    assert len(chunks) == 3
    assert [(c.page_number, c.chunk_index) for c in chunks] == [
        (1, 0),
        (1, 1),
        (4, 2),
    ]

