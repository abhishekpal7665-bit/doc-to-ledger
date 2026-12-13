from decimal import Decimal

from doc_to_ledger.audit import audit_invoice

from .conftest import make_invoice


def test_clean_invoice_passes(invoice):
    assert audit_invoice(invoice).passed


def test_wrong_total_is_flagged():
    result = audit_invoice(make_invoice(total=Decimal("25.30")))
    assert [i.code for i in result.issues] == ["TOTAL_MISMATCH"]
    assert result.issues[0].expected == Decimal("24.30")


def test_wrong_subtotal_is_flagged():
    result = audit_invoice(make_invoice(subtotal=Decimal("22.00"), total=Decimal("23.80")))
    assert "SUBTOTAL_MISMATCH" in [i.code for i in result.issues]


def test_line_mismatch_is_flagged():
    inv = make_invoice()
    inv.line_items[0].line_total = Decimal("13.50")
    codes = [i.code for i in audit_invoice(inv).issues]
    assert "LINE_MISMATCH" in codes


def test_one_cent_tolerance():
    assert audit_invoice(make_invoice(total=Decimal("24.31"))).passed
    assert not audit_invoice(make_invoice(total=Decimal("24.32"))).passed
