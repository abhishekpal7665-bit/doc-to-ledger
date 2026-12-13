"""FastAPI service: direct upload, plus a signed webhook for Make.com / Zapier / n8n."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from .config import Settings
from .extractors import build_extractor
from .pipeline import Pipeline
from .reader import SUPPORTED_SUFFIXES
from .store import ResultStore


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def create_app(settings: Settings | None = None, pipeline: Pipeline | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    pipeline = pipeline or Pipeline(
        build_extractor(settings), settings.max_retries, with_images=settings.use_vision
    )
    store = ResultStore(settings.db_path)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    app = FastAPI(title="doc-to-ledger", version="0.1.0")

    def run(content: bytes, suffix: str) -> dict:
        if suffix not in SUPPORTED_SUFFIXES:
            raise HTTPException(415, f"Unsupported file type {suffix!r}")
        if len(content) > max_bytes:
            raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB")

        digest = hashlib.sha256(content).hexdigest()
        cached = store.get(digest)
        if cached:
            return {**cached, "duplicate": True}

        # The client-supplied filename is never used as a path: only a whitelisted suffix.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"upload{suffix}"
            path.write_bytes(content)
            result = pipeline.process_path(path).to_dict()
        result["sha256"] = digest
        result["source"] = "upload" + suffix
        store.put(digest, result)
        return {**result, "duplicate": False}

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "extractor": pipeline.extractor.name}

    @app.post("/extract")
    def extract(file: UploadFile = File(...)) -> dict:
        content = file.file.read(max_bytes + 1)
        return run(content, Path(file.filename or "").suffix.lower())

    @app.post("/webhook")
    async def webhook(
        request: Request, x_signature_256: str | None = Header(default=None)
    ) -> dict:
        if not settings.webhook_secret:
            raise HTTPException(503, "Webhook disabled: set D2L_WEBHOOK_SECRET")
        body = await request.body()
        expected = sign(settings.webhook_secret, body)
        if not x_signature_256 or not hmac.compare_digest(expected, x_signature_256):
            raise HTTPException(401, "Invalid signature")

        try:
            payload = json.loads(body)
            content = base64.b64decode(payload["content_base64"], validate=True)
            suffix = Path(str(payload["filename"])).suffix.lower()
        except (KeyError, ValueError, TypeError, binascii.Error) as exc:
            raise HTTPException(422, f"Malformed payload: {exc}") from exc
        return await run_in_threadpool(run, content, suffix)

    return app
