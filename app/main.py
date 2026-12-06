import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.classification_api import router as classification_router
from app.classifiers import LLMProvider
from app.database import initialize_database, make_engine
from app.knowledge_api import knowledge_error, router as knowledge_router
from app.knowledge_documents import KnowledgeError
from app.knowledge_vectors import EmbeddingProvider
from app.retrieval import KnowledgeService
from app.request_limits import LimitAPIRequestBody
from app.response_api import router as response_router
from app.response_generation import DraftProvider
from app.tickets import router
from app.workspace_api import router as workspace_router


STATIC_DIR = Path(__file__).resolve().parent / "static"
logger = logging.getLogger(__name__)


def show_workspace() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html", headers={
        "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        "X-Content-Type-Options": "nosniff",
    })


def check_health() -> dict[str, str]:
    return {"status": "ok", "service": "resolveai"}


async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    issues = [{key: issue[key] for key in ("loc", "msg", "type")} for issue in exc.errors()]
    return JSONResponse({"detail": "Invalid request", "issues": issues}, status_code=422)


async def database_error(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
    if isinstance(exc, OperationalError):
        code = getattr(exc.orig, "sqlite_errorcode", 0) & 0xff
        if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            return JSONResponse({"detail": "Database is busy. Try again."}, status_code=503)
    logger.error("Database request failed (%s)", type(exc).__name__)
    return JSONResponse({"detail": "Database operation failed"}, status_code=500)


def create_app(database_path: Path | None = None, *, llm_provider: LLMProvider | None = None,
               embedding_provider: EmbeddingProvider | None = None, vector_path: Path | None = None,
               draft_provider: DraftProvider | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        engine = make_engine(database_path)
        path = vector_path or Path(os.getenv("RESOLVEAI_CHROMA_PATH") or f"{engine.url.database}.vectors")
        knowledge = KnowledgeService(path, provider=embedding_provider)
        try:
            initialize_database(engine)
            application.state.engine = engine
            application.state.knowledge = knowledge
            yield
        finally:
            try:
                knowledge.vector.close()
            finally:
                engine.dispose()

    application = FastAPI(
        title="ResolveAI API",
        description="API for the ResolveAI customer support workspace.",
        version="1.0.0-rc.4",
        lifespan=lifespan,
    )
    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    application.add_middleware(LimitAPIRequestBody)
    application.get("/", response_class=FileResponse, include_in_schema=False)(show_workspace)
    application.get("/api/health", tags=["System"], summary="Check API health")(check_health)
    application.add_exception_handler(RequestValidationError, validation_error)
    application.add_exception_handler(SQLAlchemyError, database_error)
    application.add_exception_handler(KnowledgeError, knowledge_error)
    application.include_router(router)
    application.include_router(classification_router)
    application.include_router(knowledge_router)
    application.include_router(response_router)
    application.include_router(workspace_router)
    application.state.llm_provider = llm_provider
    application.state.draft_provider = draft_provider
    return application


app = create_app()
