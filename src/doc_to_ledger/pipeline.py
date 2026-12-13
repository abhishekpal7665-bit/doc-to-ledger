"""Extract -> validate -> audit -> ground, with a feedback retry loop.

The LLM only transcribes. All arithmetic verdicts come from audit.py, so a model can never
"fix" a total to make the math work.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .audit import AuditIssue, AuditResult, audit_invoice
from .extractors.base import DocumentContent, Extractor
from .grounding import check_grounding
from .reader import file_sha256, read_document
from .schemas import Invoice

OK, NEEDS_REVIEW, FAILED = "ok", "needs_review", "failed"


@dataclass
class ProcessedDocument:
    source: str
    sha256: str
    status: str
    invoice: Invoice | None = None
    audit: AuditResult = field(default_factory=AuditResult)
    grounding: list[AuditIssue] = field(default_factory=list)
    attempts: int = 0
    errors: list[str] = field(default_factory=list)
    elapsed_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "sha256": self.sha256,
            "status": self.status,
            "attempts": self.attempts,
            "elapsed_s": round(self.elapsed_s, 3),
            "invoice": self.invoice.model_dump(mode="json") if self.invoice else None,
            "audit_issues": [i.code + ": " + i.message for i in self.audit.issues],
            "grounding_issues": [i.code + ": " + i.message for i in self.grounding],
            "errors": self.errors,
        }


def _format_validation_error(exc: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()
    )


class Pipeline:
    def __init__(self, extractor: Extractor, max_retries: int = 2, with_images: bool = False):
        self.extractor = extractor
        self.max_retries = max_retries
        self.with_images = with_images

    def process_path(self, path: str | Path) -> ProcessedDocument:
        path = Path(path)
        doc = read_document(path, with_images=self.with_images)
        return self.process_document(doc, sha256=file_sha256(path))

    def process_document(self, doc: DocumentContent, sha256: str = "") -> ProcessedDocument:
        started = time.perf_counter()
        result = ProcessedDocument(source=doc.source, sha256=sha256, status=FAILED)
        feedback: str | None = None
        previous_raw: dict[str, Any] | None = None

        for attempt in range(1, self.max_retries + 2):
            result.attempts = attempt
            try:
                raw = self.extractor.extract(doc, feedback)
            except Exception as exc:  # extractor/backend failure: record and stop
                result.errors.append(f"extractor error: {exc}")
                break

            if raw == previous_raw:  # deterministic extractor, retrying cannot help
                break
            previous_raw = raw

            try:
                invoice = Invoice.model_validate(raw)
            except ValidationError as exc:
                feedback = _format_validation_error(exc)
                result.errors = [f"attempt {attempt}: schema: {feedback}"]
                continue

            result.invoice = invoice
            result.errors = []
            result.audit = audit_invoice(invoice)
            result.grounding = check_grounding(invoice, doc.text) if doc.has_text_layer else []

            problems = result.audit.messages + [i.message for i in result.grounding]
            if not problems:
                result.status = OK
                break
            result.status = NEEDS_REVIEW
            feedback = "\n".join(f"- {p}" for p in problems)

        result.elapsed_s = time.perf_counter() - started
        return result
