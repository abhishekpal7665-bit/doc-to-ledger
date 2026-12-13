"""Turn an audited invoice into balanced double-entry ledger lines."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from .money import q

if TYPE_CHECKING:  # pragma: no cover
    from .schemas import Invoice

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class LedgerLine:
    date: str
    reference: str
    account: str
    debit: Decimal
    credit: Decimal
    memo: str


def ledger_entries(
    invoice: Invoice,
    expense_account: str = "Purchases",
    tax_account: str = "Input Tax Receivable",
    payable_account: str = "Accounts Payable",
) -> list[LedgerLine]:
    """Dr Purchases (+ Dr Input Tax) / Cr Accounts Payable.

    Raises ValueError if the invoice does not balance, so unaudited data never reaches the ledger.
    """
    subtotal, tax, total = q(invoice.subtotal), q(invoice.tax), q(invoice.total)
    if subtotal + tax != total:
        raise ValueError(
            f"Invoice {invoice.invoice_number} does not balance: {subtotal} + {tax} != {total}"
        )

    day = invoice.invoice_date.isoformat()
    ref = invoice.invoice_number
    memo = f"{invoice.vendor} {invoice.currency}"
    lines = [LedgerLine(day, ref, expense_account, subtotal, ZERO, memo)]
    if tax != 0:
        lines.append(LedgerLine(day, ref, tax_account, tax, ZERO, memo))
    lines.append(LedgerLine(day, ref, payable_account, ZERO, total, memo))

    assert sum(x.debit for x in lines) == sum(x.credit for x in lines)
    return lines
