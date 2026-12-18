"""Authenticated workspace routes and transactional publication of revisions."""
import hashlib
import logging
import secrets
import sqlite3
from contextlib import contextmanager
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

log = logging.getLogger(__name__)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Search(BaseModel):
    question: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    department: str | None = Field(None, max_length=80)
    document_type: str | None = Field(None, max_length=80)
    version: int | None = Field(None, ge=1)
    top_k: int = Field(5, ge=1, le=20)
    mode: Literal["dense", "bm25", "hybrid", "reranked"] = "reranked"


def routes(root, admin, service):
    root.mkdir(parents=True, exist_ok=True)
    router = APIRouter(prefix="/workspaces")

    @contextmanager
    def database(write=False):
        db = sqlite3.connect(root / "catalog.sqlite", timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS spaces(id TEXT PRIMARY KEY, secret TEXT, name TEXT);
        CREATE TABLE IF NOT EXISTS revisions(
            space TEXT, document_id TEXT, version INTEGER, revision TEXT UNIQUE,
            filename TEXT, department TEXT, document_type TEXT, sha256 TEXT,
            status TEXT, chunk_count INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(space,document_id,version));
        CREATE UNIQUE INDEX IF NOT EXISTS dedup ON revisions(space,sha256)
            WHERE status='active';
        """)

    @router.post("")
    def create(name: str = Query(min_length=1, max_length=80, pattern=r"\S"),
               authorization: str = Header("")):
        if not secrets.compare_digest(authorization.encode(), ("Bearer " + admin).encode()):
            raise HTTPException(403, "Administrator credential required")
        space, token = uuid4().hex, secrets.token_urlsafe(32)
        with database(True) as db:
            db.execute("INSERT INTO spaces VALUES(?,?,?)", (space, digest(token.encode()), name))
        return {"workspace": space, "token": token}

    def authorize(space: str, authorization: str = Header("")):
        with database() as db:
            row = db.execute("SELECT secret FROM spaces WHERE id=?", (space,)).fetchone()
        if not row or not authorization.startswith("Bearer ") or not secrets.compare_digest(
            row[0], digest(authorization[7:].encode())
        ):
            raise HTTPException(403, "Workspace access denied")
        return space

    @router.get("/{space}/documents")
    def history(space=Depends(authorize)):
        with database() as db:
            return [dict(r) for r in db.execute(
                "SELECT * FROM revisions WHERE space=? ORDER BY rowid DESC", (space,)
            )]

    def publish(space, data, filename, department, document_type, document_id):
        checksum = digest(data)
        revision = uuid4().hex
        failure = 422
        with database(True) as db:
            if document_id and not db.execute(
                "SELECT 1 FROM revisions WHERE space=? AND document_id=? AND status='active'",
                (space, document_id)
            ).fetchone():
                raise HTTPException(404, "Unknown active document")
            if db.execute("SELECT 1 FROM revisions WHERE space=? AND sha256=? AND status='active'",
                          (space, checksum)).fetchone():
                raise HTTPException(409, "Content already indexed")
            doc = document_id or uuid4().hex
            version = db.execute(
                "SELECT COALESCE(MAX(version),0)+1 FROM revisions WHERE space=? AND document_id=?",
                (space, doc)
            ).fetchone()[0]
            try:
                count = service.index_revision(data, filename, revision)
            except Exception as error:
                log.warning("Ingestion failed for revision %s (%s)", revision, type(error).__name__)
                count = 0
                failure = 422 if isinstance(error, ValueError) else 503
            if count:
                db.execute("""UPDATE revisions SET status='superseded'
                    WHERE space=? AND document_id=? AND status='active'""", (space, doc))
            db.execute("""INSERT INTO revisions VALUES(?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)""",
                       (space, doc, version, revision, filename, department, document_type,
                        checksum, "active" if count else "failed", count))
        if not count:
            raise HTTPException(failure, "Could not index revision")
        return {"document_id": doc, "version": version, "chunk_count": count, "filename": filename}

    @router.post("/{space}/documents")
    async def upload(request: Request, space=Depends(authorize),
                     filename: str = Query(min_length=1, max_length=200, pattern=r"^[^/\\:]+$"),
                     department: str = Query(min_length=1, max_length=80),
                     document_type: str = Query(min_length=1, max_length=80),
                     document_id: str | None = Query(None, pattern="^[a-f0-9]{32}$")):
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > service.settings.max_upload_bytes:
                raise HTTPException(413, "File too large")
            data.extend(chunk)
        return await run_in_threadpool(publish, space, bytes(data), filename, department,
                                       document_type, document_id)

    @router.delete("/{space}/documents/{document_id}")
    def delete(document_id: str, space=Depends(authorize)):
        with database(True) as db:
            if not db.execute("""UPDATE revisions SET status='deleted'
                    WHERE space=? AND document_id=? AND status='active'""",
                              (space, document_id)).rowcount:
                raise HTTPException(404, "Unknown active document")
        return {"status": "deleted"}

    @router.post("/{space}/query")
    def query(body: Search, space=Depends(authorize)):
        with database() as db:
            ids = [r[0] for r in db.execute("""SELECT revision FROM revisions
                WHERE space=:space AND status='active'
                AND (:department IS NULL OR department=:department)
                AND (:document_type IS NULL OR document_type=:document_type)
                AND (:version IS NULL OR version=:version)""", dict(space=space, **body.model_dump()))]
        return service.query(body.question, body.top_k, body.mode, revisions=ids)

    return router
