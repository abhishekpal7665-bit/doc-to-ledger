from datetime import date
from decimal import Decimal

import pytest

from doc_to_ledger.schemas import Invoice, LineItem


def make_invoice(**overrides) -> Invoice:
    data = dict(
        invoice_number="INV-001",
        vendor="Acme Supply Inc",
        invoice_date=date(2026, 3, 14),
        currency="USD",
        po_number="PO-1001",
        line_items=[
            LineItem(description="Bolt", quantity=Decimal("10"), unit_price=Decimal("1.25"),
                     line_total=Decimal("12.50")),
            LineItem(description="Bracket", quantity=Decimal("2"), unit_price=Decimal("5.00"),
                     line_total=Decimal("10.00")),
        ],
        subtotal=Decimal("22.50"),
        tax=Decimal("1.80"),
        total=Decimal("24.30"),
    )
    data.update(overrides)
    return Invoice(**data)


@pytest.fixture
def invoice() -> Invoice:
    return make_invoice()
