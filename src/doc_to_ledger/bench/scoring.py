"""Field-level scoring against ground truth. Pure Python so it is easy to audit."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..money import parse_money, q

SCALAR_FIELDS = ("invoice_number", "vendor", "invoice_date", "currency", "po_number")
MONEY_FIELDS = ("subtotal", "tax", "total")


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _money_equal(a: Any, b: Any) -> bool:
    try:
        return q(parse_money(a)) == q(parse_money(b))
    except (ValueError, TypeError):
        return False


@dataclass
class DocScore:
    hits: dict[str, bool] = field(default_factory=dict)
    items_tp: int = 0
    items_pred: int = 0
    items_truth: int = 0

    @property
    def exact(self) -> bool:
        return all(self.hits.values()) and self.items_tp == self.items_pred == self.items_truth


def score_document(pred: dict[str, Any] | None, truth: dict[str, Any]) -> DocScore:
    score = DocScore(items_truth=len(truth["line_items"]))
    pred = pred or {}

    for name in SCALAR_FIELDS:
        score.hits[name] = _norm(pred.get(name)) == _norm(truth.get(name))
    for name in MONEY_FIELDS:
        score.hits[name] = name in pred and _money_equal(pred[name], truth[name])

    pred_items = list(pred.get("line_items") or [])
    score.items_pred = len(pred_items)
    remaining = list(truth["line_items"])
    for item in pred_items:
        for candidate in remaining:
            if _norm(item.get("description")) == _norm(candidate["description"]) and _money_equal(
                item.get("line_total"), candidate["line_total"]
            ):
                remaining.remove(candidate)
                score.items_tp += 1
                break
    return score


def aggregate(scores: list[DocScore]) -> dict[str, float]:
    n = len(scores) or 1
    per_field = {
        name: sum(s.hits.get(name, False) for s in scores) / n
        for name in SCALAR_FIELDS + MONEY_FIELDS
    }
    tp = sum(s.items_tp for s in scores)
    pred = sum(s.items_pred for s in scores)
    truth = sum(s.items_truth for s in scores)
    precision = tp / pred if pred else 0.0
    recall = tp / truth if truth else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "field_accuracy": sum(per_field.values()) / len(per_field),
        "line_item_f1": f1,
        "line_item_precision": precision,
        "line_item_recall": recall,
        "document_exact_match": sum(s.exact for s in scores) / n,
        **{f"acc_{k}": v for k, v in per_field.items()},
    }

