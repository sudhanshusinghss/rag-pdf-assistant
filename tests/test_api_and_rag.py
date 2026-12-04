from datetime import datetime, timezone
from types import SimpleNamespace

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import get_db
from app.main import app
from app.services import gemini_service, rag_service
from app.services.rag_service import RetrievedChunk


def _sample_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Employees receive 18 paid leaves annually.")
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("app.main.init_db", lambda: None)
    monkeypatch.setattr("app.main.check_db_connection", lambda: "connected")

    def _override_db():
        yield SimpleNamespace()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_settings_normalizes_cloud_database_urls():
    s1 = Settings(
        gemini_api_key="k",
        database_url="postgres://user:pass@host:5432/db",
    )
    s2 = Settings(
        gemini_api_key="k",
        database_url="postgresql://user:pass@host:5432/db",
    )
    assert s1.database_url == "postgresql+psycopg://user:pass@host:5432/db"
    assert s2.database_url == "postgresql+psycopg://user:pass@host:5432/db"


def test_frontend_served_at_root(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    assert "RAG PDF Assistant" in response.text

    css_resp = client.get("/static/styles.css")
    assert css_resp.status_code == 200

    js_resp = client.get("/static/app.js")
    assert js_resp.status_code == 200


def test_health_endpoint(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_upload_document_success(client: TestClient, monkeypatch):
    now = datetime.now(timezone.utc)

    async def _fake_ingest(db, *, filename: str, pdf_bytes: bytes):
        assert filename == "employee-handbook.pdf"
        assert len(pdf_bytes) > 0
        return SimpleNamespace(id=1, filename=filename, created_at=now), 1, 1

    monkeypatch.setattr(rag_service, "ingest_pdf", _fake_ingest)

    response = client.post(
        "/documents/upload",
        files={"file": ("employee-handbook.pdf", _sample_pdf_bytes(), "application/pdf")},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["document"]["id"] == 1
    assert data["document"]["filename"] == "employee-handbook.pdf"
    assert data["pages_processed"] == 1
    assert data["chunks_created"] == 1


def test_upload_document_rejects_non_pdf_and_empty(client: TestClient):
    bad_type = client.post(
        "/documents/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_type.status_code == 400

    empty_pdf = client.post(
        "/documents/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_pdf.status_code == 400


def test_documents_crud_endpoints(client: TestClient, monkeypatch):
    now = datetime.now(timezone.utc)
    doc_obj = SimpleNamespace(id=1, filename="handbook.pdf", created_at=now)

    monkeypatch.setattr(rag_service, "list_documents", lambda db: [(doc_obj, 5)])
    monkeypatch.setattr(
        rag_service,
        "get_document_detail",
        lambda db, doc_id: (doc_obj, 5, [1, 2, 3])
        if doc_id == 1
        else (_ for _ in ()).throw(LookupError("Document not found")),
    )
    monkeypatch.setattr(
        rag_service,
        "delete_document",
        lambda db, doc_id: doc_obj
        if doc_id == 1
        else (_ for _ in ()).throw(LookupError("Document not found")),
    )

    list_resp = client.get("/documents")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1
    assert list_resp.json()["documents"][0]["chunk_count"] == 5

    detail_resp = client.get("/documents/1")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["pages"] == [1, 2, 3]

    missing_resp = client.get("/documents/999")
    assert missing_resp.status_code == 404

    del_resp = client.delete("/documents/1")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_id"] == 1


def test_ask_endpoint_returns_answer_and_sources(client: TestClient, monkeypatch):
    async def _fake_answer(db, *, question: str, document_id=None, top_k=None):
        assert question == "How many paid leaves are available?"
        assert document_id == 1
        return (
            "Employees receive 18 paid leaves annually.",
            [
                RetrievedChunk(
                    document_id=1,
                    filename="employee-handbook.pdf",
                    page_number=24,
                    content="Employees receive 18 paid leaves annually.",
                    score=0.9123,
                )
            ],
        )

    monkeypatch.setattr(rag_service, "answer_question", _fake_answer)

    response = client.post(
        "/ask",
        json={"question": "How many paid leaves are available?", "document_id": 1},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Employees receive 18 paid leaves annually."
    assert body["sources"][0]["document_id"] == 1
    assert body["sources"][0]["filename"] == "employee-handbook.pdf"
    assert body["sources"][0]["page_number"] == 24
    assert body["sources"][0]["score"] == 0.9123


def test_ask_endpoint_validation_and_not_found(client: TestClient, monkeypatch):
    empty_q = client.post("/ask", json={"question": ""})
    assert empty_q.status_code == 422

    async def _missing_doc(db, *, question: str, document_id=None, top_k=None):
        raise LookupError("Document with id 42 was not found.")

    monkeypatch.setattr(rag_service, "answer_question", _missing_doc)
    not_found = client.post("/ask", json={"question": "Policy?", "document_id": 42})
    assert not_found.status_code == 404


def test_summarize_endpoints(client: TestClient, monkeypatch):
    async def _fake_generate(prompt: str, *, system_instruction=None, temperature=0.2):
        return "Summary output."

    monkeypatch.setattr(gemini_service, "generate_content", _fake_generate)
    monkeypatch.setattr("app.services.llm_service.generate_content", _fake_generate)

    text_resp = client.post(
        "/summarize/text",
        json={"text": "Long policy document text.", "length": "short"},
    )
    assert text_resp.status_code == 200
    assert text_resp.json()["summary"] == "Summary output."

    pdf_resp = client.post(
        "/summarize/pdf",
        files={"file": ("policy.pdf", _sample_pdf_bytes(), "application/pdf")},
        data={"length": "medium"},
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.json()["filename"] == "policy.pdf"
    assert pdf_resp.json()["pages"] == 1

