"""Pydantic v2 schemas. Validation here is syntactic; arithmetic lives in audit.py."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, field_validator

from .money import parse_money

Money = Annotated[Decimal, BeforeValidator(parse_money)]

_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}
_NULL_WORDS = {"", "null", "none", "n/a", "na", "-"}


class LineItem(BaseModel):
    description: str = Field(min_length=1)
    quantity: Money = Decimal("1")
    unit_price: Money
    line_total: Money

    @field_validator("description")
    @classmethod
    def _tidy_description(cls, value: str) -> str:
        return " ".join(value.split())


class Invoice(BaseModel):
    invoice_number: str = Field(min_length=1)
    vendor: str = Field(min_length=1)
    invoice_date: date
    currency: str = "USD"
    po_number: str | None = None
    line_items: list[LineItem]
    subtotal: Money
    tax: Money = Decimal("0")
    total: Money

    @field_validator("invoice_number", "vendor")
    @classmethod
    def _strip(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("currency")
    @classmethod
    def _currency(cls, value: str) -> str:
        value = value.strip()
        value = _CURRENCY_SYMBOLS.get(value, value).upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("currency must be a 3-letter ISO code such as USD")
        return value

    @field_validator("po_number", mode="before")
    @classmethod
    def _po(cls, value: object) -> object:
        if value is None:
            return None
        text = str(value).strip()
        return None if text.lower() in _NULL_WORDS else text
