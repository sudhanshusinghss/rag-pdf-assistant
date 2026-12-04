import logging

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Enable pgvector extension and create database tables if missing."""
    import app.models  # noqa: F401 - register ORM models on Base.metadata

    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    except Exception as exc:
        logger.error("Failed to enable pgvector extension in PostgreSQL: %s", exc)
        raise RuntimeError(
            "Could not enable PostgreSQL 'vector' extension. Ensure pgvector is "
            "installed on the PostgreSQL server (or use the Docker pgvector image)."
        ) from exc

    Base.metadata.create_all(bind=engine)
    logger.info("Database tables verified/created successfully.")


def check_db_connection() -> str:
    """Return detailed PostgreSQL + pgvector + schema readiness status."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            has_vector = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
            if not has_vector:
                return "pgvector_missing"
            has_documents = conn.execute(
                text("SELECT to_regclass('public.documents')")
            ).scalar()
            if not has_documents:
                return "tables_missing"
        return "connected"
    except Exception as exc:
        logger.warning("Database health check failed: %s", exc)
        return "unavailable"
