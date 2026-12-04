# RAG PDF Assistant

Backend RAG (Retrieval-Augmented Generation) service built with **Python 3.12**, **FastAPI**, **PyMuPDF**, **Google Gemini**, **PostgreSQL**, **pgvector**, and **SQLAlchemy**.

## Architecture

1. **Ingestion (`POST /documents/upload`)**:
   - Validates and extracts PDF text page-by-page using **PyMuPDF** while preserving page numbers.
   - Splits text into overlapping word chunks (`500` words, `50`-word overlap by default).
   - Generates **768-dimensional** embeddings using Gemini (`gemini-embedding-001`).
   - Persists metadata and chunk vectors in PostgreSQL (`documents` & `document_chunks` tables).
2. **Question Answering (`POST /ask`)**:
   - Embeds the user question (`RETRIEVAL_QUERY`, 768 dims).
   - Searches `document_chunks` using `pgvector` cosine distance (`<=>`).
   - Prompts Gemini (`gemini-3.5-flash-lite` by default) with strictly retrieved chunks and returns the grounded answer with source filenames and page numbers.
3. **Summarization (`POST /summarize/text`, `POST /summarize/pdf`)**:
   - Summarizes raw text or uploaded PDFs in `short`, `medium`, or `detailed` formats.

## Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Check API and PostgreSQL connectivity |
| `POST` | `/documents/upload` | Upload, chunk, embed, and index a PDF |
| `GET` | `/documents` | List uploaded documents and chunk counts |
| `GET` | `/documents/{id}` | Get document metadata and indexed page numbers |
| `DELETE` | `/documents/{id}` | Delete a document and cascade-delete its chunks |
| `POST` | `/ask` | Ask a question grounded in indexed PDFs |
| `POST` | `/summarize/text` | Summarize supplied text |
| `POST` | `/summarize/pdf` | Summarize an uploaded PDF |

## Setup

### Option A — Docker Compose (recommended if local PostgreSQL lacks `pgvector`)

```powershell
docker compose up --build
```

This starts PostgreSQL 18 with `pgvector` preinstalled (`pgvector/pgvector:pg18`) and the FastAPI API on `http://localhost:8000`.

### Option B — Local Python (`uv`) + Local PostgreSQL 18

1. Install `pgvector` into your local PostgreSQL 18 server and ensure `rag_db` exists:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
   *(On Windows, building `pgvector` from source requires Visual Studio Build Tools C++ (`cl.exe`/`nmake`), or you can use Docker Option A.)*
2. Copy `.env.example` to `.env` and fill in your credentials (note: percent-encode special characters like `@` as `%40` in `DATABASE_URL`):
   ```powershell
   Copy-Item .env.example .env
   ```
   ```env
   GEMINI_API_KEY=your-key
   DATABASE_URL=postgresql+psycopg://postgres:your_password@localhost:5432/rag_db
   GEMINI_CHAT_MODEL=gemini-3.5-flash
   GEMINI_EMBEDDING_MODEL=gemini-embedding-001
   ```
3. Run the API:
   ```powershell
   uv run fastapi dev app/main.py
   ```

## Running Tests

```powershell
uv run pytest
```

