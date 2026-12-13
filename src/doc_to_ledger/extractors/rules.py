"""Deterministic baseline extractor for the synthetic dataset.

It exists so CI and demos run with no GPU, and so LLM results have a floor to beat.
It only understands the synthetic layout; it is not a general invoice parser.
"""

from __future__ import annotations

import re
from typing import Any

from .base import DocumentContent

_FIELD = re.compile(r"^(Vendor|Invoice No|Invoice Date|PO Number|Currency|Subtotal|Tax|Total)\s*:\s*(.+)$")
_ROW = re.compile(r"^(?P<desc>.+?)\s*\|\s*(?P<qty>[\d.,]+)\s*\|\s*(?P<unit>[\d.,]+)\s*\|\s*(?P<total>[\d.,]+)$")


class RuleBasedExtractor:
    name = "rules-baseline"

    def extract(self, doc: DocumentContent, feedback: str | None = None) -> dict[str, Any]:
        if not doc.has_text_layer:
            raise ValueError("rules extractor cannot read scanned documents")

        fields: dict[str, str] = {}
        items: list[dict[str, str]] = []
        for raw in doc.text.splitlines():
            line = raw.strip()
            if not line or line.lower().startswith("description"):
                continue
            if match := _FIELD.match(line):
                fields[match.group(1)] = match.group(2).strip()
            elif match := _ROW.match(line):
                items.append(
                    {
                        "description": match["desc"],
                        "quantity": match["qty"],
                        "unit_price": match["unit"],
                        "line_total": match["total"],
                    }
                )

        missing = {"Vendor", "Invoice No", "Invoice Date", "Subtotal", "Total"} - fields.keys()
        if missing or not items:
            raise ValueError(f"layout not recognised (missing: {sorted(missing)})")

        return {
            "invoice_number": fields["Invoice No"],
            "vendor": fields["Vendor"],
            "invoice_date": fields["Invoice Date"],
            "currency": fields.get("Currency", "USD"),
            "po_number": fields.get("PO Number"),
            "line_items": items,
            "subtotal": fields["Subtotal"],
            "tax": fields.get("Tax", "0"),
            "total": fields["Total"],
        }
