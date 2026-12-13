from decimal import Decimal

from doc_to_ledger.grounding import check_grounding

from .conftest import make_invoice

TEXT = """INVOICE INV-001
Bolt | 10 | 1.25 | 12.50
Bracket | 2 | 5.00 | 10.00
Subtotal: 22.50
Tax: 1.80
Total: 24.30
"""


def test_grounded_invoice_has_no_issues(invoice):
    assert check_grounding(invoice, TEXT) == []


def test_invented_number_is_caught():
    issues = check_grounding(make_invoice(total=Decimal("99.99")), TEXT)
    assert any(i.code == "UNGROUNDED_NUMBER" for i in issues)


def test_invented_invoice_number_is_caught():
    issues = check_grounding(make_invoice(invoice_number="INV-777"), TEXT)
    assert any(i.code == "UNGROUNDED_INVOICE_NUMBER" for i in issues)


def test_thousands_separator_and_symbols():
    text = "Invoice INV-001 total due $1,234.50 thank you for your business"
    inv = make_invoice(
        line_items=[], subtotal=Decimal("1234.50"), tax=Decimal("0"), total=Decimal("1234.50")
    )
    assert check_grounding(inv, text) == []


def test_scans_without_text_are_skipped(invoice):
    assert check_grounding(invoice, "") == []
