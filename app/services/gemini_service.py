import asyncio
import logging
from collections.abc import Sequence
from functools import lru_cache
from typing import Any

from google import genai
from google.genai import errors, types

from app.config import settings

logger = logging.getLogger(__name__)
_EMBED_BATCH_SIZE = 100


@lru_cache(maxsize=1)
def get_genai_client() -> genai.Client:
    """Return a cached Google GenAI client configured from settings."""
    return genai.Client(api_key=settings.gemini_api_key)


async def embed_texts(
    texts: Sequence[str],
    *,
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    """Generate 768-dimensional Gemini embeddings for one or more text strings."""
    cleaned = [text.strip() for text in texts]
    if not cleaned:
        return []
    if any(not item for item in cleaned):
        raise ValueError("Cannot generate embeddings for empty text.")

    client = get_genai_client()
    config = types.EmbedContentConfig(
        task_type=task_type,
        output_dimensionality=settings.embedding_dimensions,
    )

    vectors: list[list[float]] = []
    for start in range(0, len(cleaned), _EMBED_BATCH_SIZE):
        batch = cleaned[start : start + _EMBED_BATCH_SIZE]
        response = await client.aio.models.embed_content(
            model=settings.gemini_embedding_model,
            contents=batch,
            config=config,
        )
        embeddings = response.embeddings or []
        if len(embeddings) != len(batch):
            raise RuntimeError(
                f"Expected {len(batch)} embeddings from Gemini, got {len(embeddings)}."
            )
        for item in embeddings:
            values = list(item.values or [])
            if len(values) != settings.embedding_dimensions:
                raise RuntimeError(
                    f"Expected {settings.embedding_dimensions}-dim embedding, got {len(values)}."
                )
            vectors.append(values)

    return vectors


async def embed_query(question: str) -> list[float]:
    """Generate a query embedding optimized for document retrieval."""
    cleaned = question.strip()
    if not cleaned:
        raise ValueError("Question cannot be empty.")
    vectors = await embed_texts([cleaned], task_type="RETRIEVAL_QUERY")
    return vectors[0]


async def generate_content(
    prompt: str,
    *,
    system_instruction: str | None = None,
    temperature: float = 0.2,
) -> str:
    """Call the configured Gemini chat model with timeout and fallback support."""
    client = get_genai_client()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
    )

    candidate_models = [settings.gemini_chat_model]
    if (
        settings.gemini_fallback_chat_model
        and settings.gemini_fallback_chat_model not in candidate_models
    ):
        candidate_models.append(settings.gemini_fallback_chat_model)

    last_exc: Exception | None = None
    for index, model_name in enumerate(candidate_models):
        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                ),
                timeout=settings.gemini_request_timeout_seconds,
            )
            text = (response.text or "").strip()
            if not text:
                raise RuntimeError("Gemini returned an empty response.")
            return text
        except (errors.ServerError, TimeoutError) as exc:
            last_exc = exc
            if index < len(candidate_models) - 1:
                logger.warning(
                    "Model %s failed (%s); falling back to %s.",
                    model_name,
                    exc,
                    candidate_models[index + 1],
                )
                continue
            raise

    assert last_exc is not None
    raise last_exc


async def generate_rag_answer(
    question: str,
    context_blocks: Sequence[dict[str, Any]],
) -> str:
    """Generate a grounded answer strictly from retrieved PDF context chunks."""
    if not context_blocks:
        return "No relevant context was found in the uploaded documents."

    formatted_context = "\n\n".join(
        f"[Source: {block['filename']} | Page {block['page_number']}]\n{block['content']}"
        for block in context_blocks
    )

    system_instruction = (
        "You are a helpful document assistant. Answer the user's question using ONLY "
        "the supplied document context. If the answer is not present in the context, "
        "clearly state that the uploaded document(s) do not contain the answer. "
        "Always mention the source filename and page number(s) supporting your answer."
    )
    prompt = f"Context:\n{formatted_context}\n\nQuestion:\n{question.strip()}"
    return await generate_content(
        prompt,
        system_instruction=system_instruction,
        temperature=0.1,
    )

