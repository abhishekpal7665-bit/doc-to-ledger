from decimal import Decimal

import pytest

from doc_to_ledger.ledger import ledger_entries

from .conftest import make_invoice


def test_entries_balance(invoice):
    lines = ledger_entries(invoice)
    assert sum(x.debit for x in lines) == sum(x.credit for x in lines) == Decimal("24.30")
    assert [x.account for x in lines] == ["Purchases", "Input Tax Receivable", "Accounts Payable"]


def test_zero_tax_has_no_tax_line():
    inv = make_invoice(tax=Decimal("0"), total=Decimal("22.50"))
    assert len(ledger_entries(inv)) == 2


def test_unbalanced_invoice_never_reaches_ledger():
    with pytest.raises(ValueError):
        ledger_entries(make_invoice(total=Decimal("30.00")))
