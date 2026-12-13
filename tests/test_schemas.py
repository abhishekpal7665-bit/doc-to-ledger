import pytest
from pydantic import ValidationError

from doc_to_ledger.schemas import Invoice


def raw(**overrides):
    data = {
        "invoice_number": " INV-9 ", "vendor": "Acme  Inc", "invoice_date": "2026-01-05",
        "currency": "$", "po_number": "N/A",
        "line_items": [{"description": "Item", "quantity": "2", "unit_price": "$5.00",
                        "line_total": "10.00"}],
        "subtotal": "10.00", "tax": "0", "total": "10.00",
    }
    data.update(overrides)
    return data


def test_cleaning():
    inv = Invoice.model_validate(raw())
    assert inv.invoice_number == "INV-9"
    assert inv.vendor == "Acme Inc"
    assert inv.currency == "USD"
    assert inv.po_number is None


def test_bad_date_is_rejected():
    with pytest.raises(ValidationError):
        Invoice.model_validate(raw(invoice_date="14th of March"))


def test_bad_currency_is_rejected():
    with pytest.raises(ValidationError):
        Invoice.model_validate(raw(currency="dollars"))
