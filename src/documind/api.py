"""FastAPI HTTP surface for the DocuMind service."""
from collections.abc import AsyncIterator
from typing import Annotated, Literal

import os
import sqlite3
from dataclasses import replace
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .generation import ProviderError
from .index import ChunkLimitError, IndexConfigurationError
from .ingestion import DocumentError, DocumentFormatError, DocumentSizeError
from .retrieval import RetrievalMode
from .service import DocuMindService, Settings


class Citation(BaseModel):
    chunk_id: str
    filename: str
    excerpt: str
    page: int | None = None
    line_start: int | None = None
    line_end: int | None = None


class Timings(BaseModel):
    retrieval: float
    generation: float
    end_to_end: float


class QueryRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    top_k: Annotated[int, Field(strict=True, ge=1, le=20)] = 5
    mode: RetrievalMode = "reranked"


class QueryResponse(BaseModel):
    status: Literal["answered", "insufficient_evidence", "clarification_required"]
    answer: str
    citations: list[Citation]
    timings_ms: Timings


class DocumentResponse(BaseModel):
    document_id: str
    filename: str
    chunk_count: int


class ErrorResponse(BaseModel):
    code: str
    detail: str


class UploadBodyTooLarge(MultiPartException):
    """The multipart envelope exceeds its request limit."""


async def bounded_upload(request: Request, limit: int) -> AsyncIterator[bytes]:
    received = 0
    async for data in request.stream():
        received += len(data)
        if received > limit:
            raise UploadBodyTooLarge("The upload exceeds the configured size limit.")
        yield data


def error(status: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"code": code, "detail": detail})


UPLOAD_SCHEMA = {
    "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"],
        "properties": {"file": {"type": "string", "format": "binary"}},
    }}}},
}
UPLOAD_ERRORS = {status: {"model": ErrorResponse} for status in (413, 415, 422, 503)}
QUERY_ERRORS = {status: {"model": ErrorResponse} for status in (422, 503)}


def create_app(service: DocuMindService | None = None) -> FastAPI:
    if service is None:
        service = DocuMindService(Settings.from_environment())
    app = FastAPI(title="DocuMind", version="0.1.0")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return error(422, "invalid_request", "The request does not match the expected schema.")

    @app.exception_handler(ProviderError)
    async def provider_unavailable(_request: Request, _exc: ProviderError) -> JSONResponse:
        return error(503, "provider_unavailable", "The model provider is unavailable or timed out.")

    @app.exception_handler(sqlite3.OperationalError)
    @app.exception_handler(IndexConfigurationError)
    @app.exception_handler(OSError)
    async def index_unavailable(_request: Request, _exc: Exception) -> JSONResponse:
        return error(503, "index_unavailable", "The document index is unavailable.")

    try:
        from chromadb.errors import ChromaError
    except ModuleNotFoundError as exc:
        if exc.name != "chromadb":
            raise
        app.add_exception_handler(ModuleNotFoundError, index_unavailable)
    else:
        app.add_exception_handler(ChromaError, index_unavailable)

    @app.get("/health", responses={503: {"model": ErrorResponse}})
    def health() -> dict[str, str]:
        service.health()
        return {"status": "ok"}

    admin = os.getenv("DOCUMIND_ADMIN_TOKEN")
    host = os.getenv("DOCUMIND_HOST", "127.0.0.1").strip().lower()
    if admin is None and host not in ("127.0.0.1", "localhost", "::1"):
        raise RuntimeError(
            "DOCUMIND_ADMIN_TOKEN is required when DOCUMIND_HOST is not loopback; "
            "legacy unscoped routes must not be exposed on a non-loopback bind."
        )
    if admin is not None:
        from .workspaces import routes
        if len(admin.strip()) < 32:
            raise ValueError("DOCUMIND_ADMIN_TOKEN requires at least 32 characters")
        root = service.settings.data_dir / "workspaces"
        service = DocuMindService(replace(service.settings, data_dir=root))
        app.include_router(routes(root, admin, service))
        return app

    @app.post("/documents", response_model=DocumentResponse, responses=UPLOAD_ERRORS,
              openapi_extra=UPLOAD_SCHEMA)
    async def documents(request: Request):
        content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        if content_type != "multipart/form-data":
            return error(422, "invalid_request", "Upload one document using the file field.")
        maximum = service.settings.max_upload_bytes
        # Permit form headers and boundaries in addition to the actual file bytes.
        envelope_limit = maximum + 65_536
        from python_multipart.exceptions import MultipartParseError
        parser = MultiPartParser(request.headers, bounded_upload(request, envelope_limit),
                                 max_files=1, max_fields=0)
        parser.spool_max_size = envelope_limit
        try:
            form = await parser.parse()
            try:
                upload = form.get("file")
                if not isinstance(upload, UploadFile) or not upload.filename:
                    return error(422, "invalid_request", "Upload one document using the file field.")
                data = await upload.read(maximum + 1)
                filename = upload.filename
            finally:
                await form.close()
            return await run_in_threadpool(service.ingest, data, filename)
        except (UploadBodyTooLarge, DocumentSizeError):
            return error(413, "document_too_large", "The upload exceeds the configured size limit.")
        except DocumentFormatError as exc:
            return error(415, "unsupported_format", str(exc))
        except (MultiPartException, MultipartParseError):
            return error(422, "invalid_request", "The multipart upload could not be read.")
        except (DocumentError, ChunkLimitError) as exc:
            return error(422, "invalid_document", str(exc))

    @app.post("/query", response_model=QueryResponse, response_model_exclude_none=True,
              responses=QUERY_ERRORS)
    def query(payload: QueryRequest) -> dict:
        return service.query(payload.question, payload.top_k, payload.mode)

    return app


app = create_app()
