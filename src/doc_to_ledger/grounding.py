"""Hallucination guard: every extracted number must literally appear in the source text.

This runs only when the document has a text layer. For scans, grounding needs OCR text
and is skipped (the benchmark reports this separately).
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import TYPE_CHECKING

from .audit import AuditIssue
from .money import parse_money, q

if TYPE_CHECKING:  # pragma: no cover
    from .schemas import Invoice

MIN_TEXT_CHARS = 20
_NUMBER = re.compile(r"\d[\d.,]*\d|\d")


def _alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def numbers_in(text: str) -> set[Decimal]:
    found: set[Decimal] = set()
    for token in _NUMBER.findall(text):
        for candidate in (token, token.replace(",", "")):
            try:
                found.add(q(parse_money(candidate)))
            except ValueError:
                continue
    return found


def check_grounding(invoice: Invoice, text: str) -> list[AuditIssue]:
    if len(text.strip()) < MIN_TEXT_CHARS:
        return []

    issues: list[AuditIssue] = []
    present = numbers_in(text)

    if _alnum(invoice.invoice_number) not in _alnum(text):
        issues.append(
            AuditIssue(
                "UNGROUNDED_INVOICE_NUMBER",
                f"Invoice number '{invoice.invoice_number}' does not appear in the document.",
            )
        )

    checks: list[tuple[str, Decimal]] = [
        ("subtotal", invoice.subtotal),
        ("tax", invoice.tax),
        ("total", invoice.total),
    ]
    for index, item in enumerate(invoice.line_items, start=1):
        checks.append((f"line {index} unit price", item.unit_price))
        checks.append((f"line {index} total", item.line_total))

    for label, value in checks:
        if value == 0:
            continue
        if q(value) not in present:
            issues.append(
                AuditIssue(
                    "UNGROUNDED_NUMBER",
                    f"The {label} value {value} does not appear anywhere in the document.",
                    actual=value,
                )
            )
    return issues
