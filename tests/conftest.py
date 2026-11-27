import os

# Provide fallback settings so tests run cleanly in CI without a local .env file.
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-api-key")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/rag_db",
)

