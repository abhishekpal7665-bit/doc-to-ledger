"""Deterministic arithmetic audit. No LLM is involved: the same input gives the same verdict."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING

from .money import q

if TYPE_CHECKING:  # pragma: no cover
    from .schemas import Invoice

DEFAULT_TOLERANCE = Decimal("0.01")


@dataclass(frozen=True)
class AuditIssue:
    code: str
    message: str
    line: int | None = None
    expected: Decimal | None = None
    actual: Decimal | None = None


@dataclass
class AuditResult:
    issues: list[AuditIssue] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.issues

    @property
    def messages(self) -> list[str]:
        return [issue.message for issue in self.issues]


def audit_invoice(invoice: Invoice, tolerance: Decimal = DEFAULT_TOLERANCE) -> AuditResult:
    """Check that line items, subtotal, tax and total are internally consistent."""
    result = AuditResult()

    if not invoice.line_items:
        result.issues.append(AuditIssue("NO_LINE_ITEMS", "Invoice has no line items."))

    running = Decimal("0")
    for index, item in enumerate(invoice.line_items, start=1):
        expected = q(item.quantity * item.unit_price)
        if abs(expected - item.line_total) > tolerance:
            result.issues.append(
                AuditIssue(
                    "LINE_MISMATCH",
                    f"Line {index} ('{item.description}'): quantity {item.quantity} x unit price "
                    f"{item.unit_price} = {expected}, but line total is {item.line_total}.",
                    line=index,
                    expected=expected,
                    actual=item.line_total,
                )
            )
        running += item.line_total

    if invoice.line_items and abs(q(running) - invoice.subtotal) > tolerance:
        result.issues.append(
            AuditIssue(
                "SUBTOTAL_MISMATCH",
                f"Line totals add up to {q(running)}, but subtotal is {invoice.subtotal}.",
                expected=q(running),
                actual=invoice.subtotal,
            )
        )

    expected_total = q(invoice.subtotal + invoice.tax)
    if abs(expected_total - invoice.total) > tolerance:
        result.issues.append(
            AuditIssue(
                "TOTAL_MISMATCH",
                f"Subtotal {invoice.subtotal} + tax {invoice.tax} = {expected_total}, "
                f"but total is {invoice.total}.",
                expected=expected_total,
                actual=invoice.total,
            )
        )

    return result
