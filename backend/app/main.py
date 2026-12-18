"""LegalDocReader API — application entry point."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.db.indexes import ensure_indexes
from app.db.mongo import close_mongo_connection, connect_to_mongo
from app.services.document_processing import recover_interrupted_indexing

logging.basicConfig(
    level=logging.INFO if not settings.is_prod else logging.WARNING,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("app")


def _warm_up_ai() -> None:
    """Load the embedding model and the BM25 index so the first question is not slow.

    Runs in a worker thread after startup; any failure is logged and the chat
    simply pays the cost on its first request instead.
    """
    try:
        from app.ai import embeddings
        from app.services import knowledge_service

        from scripts.build_index import ensure_knowledge_base

        ensure_knowledge_base()
        embeddings.warm_up()
        knowledge_service._lexical("warm up", 1)  # noqa: SLF001
        logger.info("AI warm-up complete")
    except Exception:  # noqa: BLE001
        logger.exception("AI warm-up failed; the first chat request will load lazily")


@asynccontextmanager
async def lifespan(_: FastAPI):
    database = await connect_to_mongo()
    try:
        await ensure_indexes(database)
    except Exception:  # noqa: BLE001 - startup must not die if Mongo is briefly down
        # /health will report the database as down; indexes are retried next start.
        logger.exception("Could not create MongoDB indexes at startup")
    try:
        await recover_interrupted_indexing()
    except Exception:  # noqa: BLE001 - recovery is best-effort at startup
        logger.exception("Could not recover interrupted document indexing")
    if settings.APP_ENV != "test" and settings.AI_WARMUP_ON_STARTUP:
        asyncio.get_running_loop().run_in_executor(None, _warm_up_ai)
    yield
    await close_mongo_connection()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description=(
        "Authentication foundation for LegalDocReader, a bilingual (English/Urdu) "
        "legal and policy document analyzer. Use **Authorize** to send a bearer token."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# A document's extracted text and the longer lists compress to a fraction of
# their size; tiny responses are left alone.
app.add_middleware(GZipMiddleware, minimum_size=1024)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {
        "name": settings.APP_NAME,
        "version": "0.1.0",
        "docs": "/docs",
        "api": settings.API_V1_PREFIX,
    }
