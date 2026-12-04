import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import check_db_connection, init_db
from app.routes.ask import router as ask_router
from app.routes.documents import router as documents_router
from app.routes.summarize import router as summarize_router
from app.schemas import HealthResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema and pgvector extension on startup."""
    try:
        init_db()
    except Exception as exc:
        logger.warning("Database initialization skipped/failed on startup: %s", exc)
    yield


app = FastAPI(
    title="RAG PDF Assistant",
    version="0.1.0",
    description=(
        "FastAPI RAG backend using PyMuPDF, Google Gemini embeddings & chat, "
        "and PostgreSQL + pgvector."
    ),
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def disable_frontend_cache(request: Request, call_next):
    """Prevent stale browser caching of HTML/CSS/JS frontend assets."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return response


app.include_router(documents_router)
app.include_router(ask_router)
app.include_router(summarize_router)


@app.get("/", include_in_schema=False)
async def serve_frontend() -> FileResponse:
    """Serve the single-page web frontend."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check() -> HealthResponse:
    """Return application and database connectivity status."""
    db_status = check_db_connection()
    return HealthResponse(status="ok", database=db_status)
