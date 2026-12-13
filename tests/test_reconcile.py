from datetime import date
from decimal import Decimal

from doc_to_ledger.reconcile import find_duplicates, match_payments, match_purchase_orders

from .conftest import make_invoice


def kinds(findings):
    return sorted(f.kind for f in findings)


def test_exact_duplicate_detected():
    a, b = make_invoice(), make_invoice(vendor="ACME Supply, Inc.")
    assert kinds(find_duplicates([a, b])) == ["DUPLICATE_INVOICE"]


def test_possible_duplicate_under_new_number():
    a, b = make_invoice(), make_invoice(invoice_number="INV-002")
    assert kinds(find_duplicates([a, b])) == ["POSSIBLE_DUPLICATE"]


def test_different_invoices_are_not_duplicates():
    a = make_invoice()
    b = make_invoice(invoice_number="INV-002", invoice_date=date(2026, 4, 1))
    assert find_duplicates([a, b]) == []


PO = [{"po_number": "PO-1001", "vendor": "Acme Supply", "amount": "20.00"}]


def test_over_po_limit():
    assert "OVER_PO_LIMIT" in kinds(match_purchase_orders([make_invoice()], PO))


def test_within_po_limit_is_clean():
    po = [{"po_number": "PO-1001", "vendor": "Acme Supply", "amount": "24.30"}]
    assert match_purchase_orders([make_invoice()], po) == []


def test_unknown_po_and_missing_po():
    findings = match_purchase_orders(
        [make_invoice(po_number="PO-9999"), make_invoice(invoice_number="X", po_number=None)], PO
    )
    assert kinds(findings) == ["NO_PO", "UNKNOWN_PO"]


def test_payment_matching():
    inv = make_invoice()
    paid = [{"id": 1, "vendor": "Acme Supply", "amount": "24.30", "reference": "Pay INV-001"}]
    assert match_payments([inv], paid) == []


def test_partial_unpaid_and_orphan():
    inv = make_invoice()
    partial = [{"id": 1, "vendor": "Acme", "amount": "10.00", "reference": "INV-001"}]
    assert kinds(match_payments([inv], partial)) == ["PARTIAL_PAYMENT"]
    assert kinds(match_payments([inv], [])) == ["UNPAID"]
    stray = [{"id": 9, "vendor": "Other", "amount": "5.00", "reference": "misc"}]
    assert kinds(match_payments([inv], stray)) == ["ORPHAN_PAYMENT", "UNPAID"]


def test_overpayment_amount_fallback_match():
    inv = make_invoice()
    pay = [{"id": 1, "vendor": "Acme Supply Inc", "amount": "24.30", "reference": "wire"}]
    assert match_payments([inv], pay) == []
    pay2 = [{"id": 1, "vendor": "Acme", "amount": "30.00", "reference": "INV-001"}]
    assert kinds(match_payments([inv], pay2)) == ["OVERPAYMENT"]
    assert Decimal(pay2[0]["amount"]) > inv.total
