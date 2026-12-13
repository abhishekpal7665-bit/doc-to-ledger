"""Money parsing and rounding helpers. All arithmetic uses Decimal, never float."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
_NON_NUMERIC = re.compile(r"[^\d.,]")


def q(value: Decimal) -> Decimal:
    """Round to cents using accounting-style half-up rounding."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_money(value: object) -> Decimal:
    """Parse '$1,234.50', '1.234,50', '(45.00)', 12.5 or Decimal into a Decimal.

    Raises ValueError for anything that cannot be read unambiguously.
    """
    if isinstance(value, bool):
        raise ValueError(f"not a money value: {value!r}")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    if not isinstance(value, str):
        raise ValueError(f"not a money value: {value!r}")

    text = value.strip()
    negative = text.startswith("-") or (text.startswith("(") and text.endswith(")"))
    digits = _NON_NUMERIC.sub("", text)
    if not digits or not any(ch.isdigit() for ch in digits):
        raise ValueError(f"not a money value: {value!r}")

    if "," in digits and "." in digits:
        if digits.rfind(",") > digits.rfind("."):  # European: 1.234,56
            digits = digits.replace(".", "").replace(",", ".")
        else:  # US/UK/Indian: 1,234.56
            digits = digits.replace(",", "")
    elif "," in digits:
        head, _, tail = digits.rpartition(",")
        if len(tail) == 3:  # thousands separator: 1,234
            digits = digits.replace(",", "")
        else:  # decimal comma: 12,50
            digits = head.replace(",", "") + "." + tail

    try:
        number = Decimal(digits)
    except InvalidOperation as exc:
        raise ValueError(f"not a money value: {value!r}") from exc
    return -number if negative else number
