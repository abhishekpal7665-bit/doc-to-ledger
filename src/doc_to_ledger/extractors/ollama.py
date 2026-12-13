"""Local LLM extractor using Ollama's structured-output API. Nothing leaves the machine."""

from __future__ import annotations

import base64
import json
from typing import Any

import httpx

from .base import DocumentContent

_MONEY = {"type": "number"}
INVOICE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "invoice_number": {"type": "string"},
        "vendor": {"type": "string"},
        "invoice_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "currency": {"type": "string", "description": "3-letter ISO code"},
        "po_number": {"type": ["string", "null"]},
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "quantity": _MONEY,
                    "unit_price": _MONEY,
                    "line_total": _MONEY,
                },
                "required": ["invoice_number", "vendor", "invoice_date", "currency", "po_number", "line_items", "subtotal", "tax", "total"],
            },
        },
        "subtotal": _MONEY,
        "tax": _MONEY,
        "total": _MONEY,
    },
    "required": ["invoice_number", "vendor", "invoice_date", "currency", "po_number", "line_items", "subtotal", "tax", "total"],
}

SYSTEM_PROMPT = (
    "You are a precise document transcription engine. Extract invoice data exactly as printed. "
    "Never calculate, infer or fix numbers. If the document contains an arithmetic error, copy "
    "it as printed; a separate auditor checks the math. Use null when a field is absent. "
    "Dates must be ISO format YYYY-MM-DD. Return JSON only."
)


class OllamaExtractor:
    def __init__(
        self,
        model: str,
        base_url: str = "http://localhost:11434",
        use_vision: bool = False,
        timeout: float = 300.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self.name = f"ollama:{model}" + ("+vision" if use_vision else "")
        self.use_vision = use_vision
        self._url = base_url.rstrip("/") + "/api/chat"
        self._client = client or httpx.Client(timeout=timeout)

    def extract(self, doc: DocumentContent, feedback: str | None = None) -> dict[str, Any]:
        send_images = (self.use_vision or not doc.has_text_layer) and bool(doc.page_images)
        if send_images:
            prompt = "Extract the invoice shown in the attached page image(s)."
        else:
            prompt = f"Extract the invoice from this document text:\n\n{doc.text}"
        if feedback:
            prompt += (
                "\n\nYour previous answer was rejected for these reasons:\n"
                f"{feedback}\n"
                "Re-read the document and correct transcription mistakes only. "
                "Do not change a value unless the document itself shows a different value."
            )

        user: dict[str, Any] = {"role": "user", "content": prompt}
        if send_images:
            user["images"] = [base64.b64encode(img).decode() for img in doc.page_images]

        payload = {
            "model": self.model,
            "stream": False,
            "format": INVOICE_SCHEMA,
            "options": {"temperature": 0, "seed": 42},
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, user],
        }
        response = self._client.post(self._url, json=payload)
        response.raise_for_status()
        return json.loads(response.json()["message"]["content"])
