from decimal import Decimal

import pytest

from doc_to_ledger.money import parse_money, q


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("$1,234.50", "1234.50"),
        ("1.234,56", "1234.56"),
        ("12,50", "12.50"),
        ("1,234", "1234"),
        ("(45.00)", "-45.00"),
        ("-7.10", "-7.10"),
        ("12,34,567.50", "1234567.50"),
        (12.5, "12.5"),
        (3, "3"),
    ],
)
def test_parse_money(raw, expected):
    assert parse_money(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["", "abc", None, True, "--"])
def test_parse_money_rejects(raw):
    with pytest.raises(ValueError):
        parse_money(raw)


def test_rounding_is_half_up():
    assert q(Decimal("2.675")) == Decimal("2.68")
