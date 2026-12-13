"""Cross-document checks: duplicates, purchase-order limits and payment matching."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from .money import parse_money, q

if TYPE_CHECKING:  # pragma: no cover
    from .schemas import Invoice

_VENDOR_NOISE = re.compile(r"\b(inc|llc|ltd|limited|gmbh|pvt|corp|corporation|co|company|plc)\b")
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Finding:
    kind: str
    severity: str  # high | medium | low
    invoice_number: str
    message: str


def _alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def normalize_vendor(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    return " ".join(_VENDOR_NOISE.sub(" ", cleaned).split())


def find_duplicates(invoices: list[Invoice]) -> list[Finding]:
    findings: list[Finding] = []

    by_number: dict[tuple[str, str], list[Invoice]] = defaultdict(list)
    by_amount: dict[tuple[str, Decimal, str], list[Invoice]] = defaultdict(list)
    for inv in invoices:
        vendor = normalize_vendor(inv.vendor)
        by_number[(vendor, _alnum(inv.invoice_number))].append(inv)
        by_amount[(vendor, q(inv.total), inv.invoice_date.isoformat())].append(inv)

    flagged: set[int] = set()
    for group in by_number.values():
        if len(group) > 1:
            for inv in group[1:]:
                flagged.add(id(inv))
                findings.append(
                    Finding(
                        "DUPLICATE_INVOICE",
                        "high",
                        inv.invoice_number,
                        f"Invoice {inv.invoice_number} from {inv.vendor} appears {len(group)} times.",
                    )
                )

    for group in by_amount.values():
        distinct = {_alnum(i.invoice_number) for i in group}
        if len(group) > 1 and len(distinct) > 1:
            for inv in group[1:]:
                if id(inv) in flagged:
                    continue
                findings.append(
                    Finding(
                        "POSSIBLE_DUPLICATE",
                        "medium",
                        inv.invoice_number,
                        f"{inv.vendor} billed {inv.total} on {inv.invoice_date} under several "
                        f"invoice numbers ({', '.join(sorted(i.invoice_number for i in group))}).",
                    )
                )
    return findings


def match_purchase_orders(
    invoices: list[Invoice],
    purchase_orders: list[dict[str, Any]],
    tolerance_pct: Decimal = Decimal("0.02"),
) -> list[Finding]:
    """Each PO dict needs: po_number, vendor, amount."""
    pos = {_alnum(str(po["po_number"])): po for po in purchase_orders}
    findings: list[Finding] = []
    billed: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    last_invoice: dict[str, str] = {}

    for inv in invoices:
        if not inv.po_number:
            findings.append(
                Finding("NO_PO", "low", inv.invoice_number, "Invoice carries no PO number.")
            )
            continue
        key = _alnum(inv.po_number)
        po = pos.get(key)
        if po is None:
            findings.append(
                Finding(
                    "UNKNOWN_PO",
                    "high",
                    inv.invoice_number,
                    f"PO {inv.po_number} does not exist in the purchase-order list.",
                )
            )
            continue
        if normalize_vendor(po["vendor"]) != normalize_vendor(inv.vendor):
            findings.append(
                Finding(
                    "PO_VENDOR_MISMATCH",
                    "medium",
                    inv.invoice_number,
                    f"PO {inv.po_number} was issued to {po['vendor']}, invoice is from {inv.vendor}.",
                )
            )
        billed[key] += inv.total
        last_invoice[key] = inv.invoice_number

    for key, total in billed.items():
        po = pos[key]
        limit = q(parse_money(po["amount"]) * (Decimal("1") + tolerance_pct))
        if total > limit:
            over = q(total - parse_money(po["amount"]))
            findings.append(
                Finding(
                    "OVER_PO_LIMIT",
                    "high",
                    last_invoice[key],
                    f"Invoices against PO {po['po_number']} total {q(total)}, which exceeds the "
                    f"approved {po['amount']} by {over}.",
                )
            )
    return findings


def match_payments(
    invoices: list[Invoice],
    payments: list[dict[str, Any]],
) -> list[Finding]:
    """Each payment dict needs: id, vendor, amount, reference."""
    findings: list[Finding] = []
    used: set[str] = set()
    paid: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))

    for index, inv in enumerate(invoices):
        needle = _alnum(inv.invoice_number)
        for pay in payments:
            if str(pay["id"]) not in used and needle and needle in _alnum(str(pay["reference"])):
                used.add(str(pay["id"]))
                paid[index] += parse_money(pay["amount"])

    for index, inv in enumerate(invoices):
        if index in paid:
            continue
        vendor = normalize_vendor(inv.vendor)
        for pay in payments:
            if (
                str(pay["id"]) not in used
                and normalize_vendor(pay["vendor"]) == vendor
                and q(parse_money(pay["amount"])) == q(inv.total)
            ):
                used.add(str(pay["id"]))
                paid[index] += parse_money(pay["amount"])
                break

    for index, inv in enumerate(invoices):
        if index not in paid:
            findings.append(
                Finding("UNPAID", "medium", inv.invoice_number, f"No payment found for {inv.total}.")
            )
            continue
        diff = q(paid[index] - inv.total)
        if diff < -CENT:
            findings.append(
                Finding(
                    "PARTIAL_PAYMENT",
                    "medium",
                    inv.invoice_number,
                    f"Paid {q(paid[index])} of {inv.total}; {abs(diff)} outstanding.",
                )
            )
        elif diff > CENT:
            findings.append(
                Finding(
                    "OVERPAYMENT",
                    "high",
                    inv.invoice_number,
                    f"Paid {q(paid[index])} against {inv.total}; overpaid by {diff}.",
                )
            )

    for pay in payments:
        if str(pay["id"]) not in used:
            findings.append(
                Finding(
                    "ORPHAN_PAYMENT",
                    "medium",
                    str(pay["reference"]),
                    f"Payment {pay['id']} of {pay['amount']} to {pay['vendor']} matches no invoice.",
                )
            )
    return findings
