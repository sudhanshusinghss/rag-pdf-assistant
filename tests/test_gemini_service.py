from types import SimpleNamespace

import pytest

from app.services import gemini_service


class _FakeAsyncModels:
    def __init__(self, *, dims: int = 768) -> None:
        self.dims = dims
        self.embed_calls: list[dict] = []
        self.generate_calls: list[dict] = []

    async def embed_content(self, *, model, contents, config):
        self.embed_calls.append({"model": model, "contents": contents, "config": config})
        return SimpleNamespace(
            embeddings=[
                SimpleNamespace(values=[0.01] * self.dims) for _ in contents
            ]
        )

    async def generate_content(self, *, model, contents, config):
        self.generate_calls.append({"model": model, "contents": contents, "config": config})
        return SimpleNamespace(
            text="Employees receive 18 paid leaves annually (employee-handbook.pdf, Page 24)."
        )


@pytest.mark.anyio
async def test_embed_texts_returns_768_dim_vectors(monkeypatch):
    fake_models = _FakeAsyncModels(dims=768)
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    monkeypatch.setattr(gemini_service, "get_genai_client", lambda: fake_client)

    vectors = await gemini_service.embed_texts(["Chunk one", "Chunk two"])

    assert len(vectors) == 2
    assert all(len(v) == 768 for v in vectors)
    assert fake_models.embed_calls[0]["config"].output_dimensionality == 768
    assert fake_models.embed_calls[0]["config"].task_type == "RETRIEVAL_DOCUMENT"


@pytest.mark.anyio
async def test_embed_texts_validates_dimension_mismatch(monkeypatch):
    fake_models = _FakeAsyncModels(dims=256)
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    monkeypatch.setattr(gemini_service, "get_genai_client", lambda: fake_client)

    with pytest.raises(RuntimeError, match="768-dim"):
        await gemini_service.embed_texts(["Chunk one"])


@pytest.mark.anyio
async def test_generate_rag_answer_includes_context_and_page_numbers(monkeypatch):
    fake_models = _FakeAsyncModels()
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    monkeypatch.setattr(gemini_service, "get_genai_client", lambda: fake_client)

    answer = await gemini_service.generate_rag_answer(
        "How many paid leaves?",
        [
            {
                "document_id": 1,
                "filename": "employee-handbook.pdf",
                "page_number": 24,
                "content": "Employees receive 18 paid leaves annually.",
            }
        ],
    )

    assert "18 paid leaves" in answer
    call = fake_models.generate_calls[0]
    assert "employee-handbook.pdf | Page 24" in call["contents"]
    assert "using ONLY the supplied document context" in call["config"].system_instruction


@pytest.mark.anyio
async def test_generate_content_falls_back_on_timeout(monkeypatch):
    calls: list[str] = []

    class _FallbackModels:
        async def generate_content(self, *, model, contents, config):
            calls.append(model)
            if len(calls) == 1:
                raise TimeoutError("primary timed out")
            return SimpleNamespace(text="Fallback answer")

    fake_client = SimpleNamespace(aio=SimpleNamespace(models=_FallbackModels()))
    monkeypatch.setattr(gemini_service, "get_genai_client", lambda: fake_client)

    result = await gemini_service.generate_content("Hello")

    assert result == "Fallback answer"
    assert len(calls) == 2

