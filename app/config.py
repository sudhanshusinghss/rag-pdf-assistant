from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str
    database_url: str
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_chat_model: str = "gemini-3-flash-preview"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_request_timeout_seconds: int = 25
    embedding_dimensions: int = 768
    chunk_size_words: int = 500
    chunk_overlap_words: int = 50
    retrieval_top_k: int = 5
    documents_dir: str = "documents"
    max_upload_size_mb: int = 25

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Ensure cloud postgres:// or postgresql:// URLs use the psycopg v3 driver."""
        url = value.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url.removeprefix("postgres://")
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url.removeprefix("postgresql://")
        return url

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
