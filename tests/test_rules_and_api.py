import base64
import json
import random

from fastapi.testclient import TestClient

from doc_to_ledger.api import create_app, sign
from doc_to_ledger.bench.generate import build_invoice, render_lines
from doc_to_ledger.config import Settings
from doc_to_ledger.extractors.base import DocumentContent
from doc_to_ledger.extractors.rules import RuleBasedExtractor
from doc_to_ledger.pipeline import Pipeline


def test_rules_extractor_round_trips_generated_invoices():
    rng = random.Random(3)
    for i in range(20):
        invoice, _ = build_invoice(rng, i, error_rate=0.0)
        text = "\n".join(render_lines(invoice))
        raw = RuleBasedExtractor().extract(DocumentContent("x", text))
        assert raw["invoice_number"] == invoice["invoice_number"]
        assert len(raw["line_items"]) == len(invoice["line_items"])
        assert str(invoice["total"]) == raw["total"]


def make_client(tmp_path, secret="s3cret"):
    settings = Settings(extractor="rules", webhook_secret=secret, db_path=str(tmp_path / "t.db"))
    return TestClient(create_app(settings, Pipeline(RuleBasedExtractor())))


def payload(text: str) -> bytes:
    body = {"filename": "inv.txt", "content_base64": base64.b64encode(text.encode()).decode()}
    return json.dumps(body).encode()


def sample_text() -> str:
    invoice, _ = build_invoice(random.Random(1), 0, error_rate=0.0)
    return "\n".join(render_lines(invoice))


def test_health(tmp_path):
    assert make_client(tmp_path).get("/health").json()["status"] == "ok"


def test_webhook_rejects_bad_signature(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/webhook", content=payload(sample_text()),
                    headers={"X-Signature-256": "sha256=deadbeef"})
    assert r.status_code == 401


def test_webhook_processes_then_dedupes(tmp_path):
    client = make_client(tmp_path)
    body = payload(sample_text())
    headers = {"X-Signature-256": sign("s3cret", body)}
    first = client.post("/webhook", content=body, headers=headers).json()
    second = client.post("/webhook", content=body, headers=headers).json()
    assert first["status"] == "ok" and first["duplicate"] is False
    assert second["duplicate"] is True and second["sha256"] == first["sha256"]


def test_webhook_disabled_without_secret(tmp_path):
    client = make_client(tmp_path, secret="")
    assert client.post("/webhook", content=b"{}").status_code == 503


def test_rejects_unsupported_file_type(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/extract", files={"file": ("evil.exe", b"x", "application/octet-stream")})
    assert r.status_code == 415
