from doc_to_ledger.bench.scoring import aggregate, score_document

TRUTH = {
    "invoice_number": "INV-1", "vendor": "Acme", "invoice_date": "2026-01-01", "currency": "USD",
    "po_number": None, "subtotal": "10.00", "tax": "0.00", "total": "10.00",
    "line_items": [{"description": "Bolt", "quantity": "1", "unit_price": "10.00",
                    "line_total": "10.00"}],
}


def test_perfect_prediction():
    pred = {**TRUTH, "vendor": "  acme "}
    score = score_document(pred, TRUTH)
    assert score.exact
    assert aggregate([score])["field_accuracy"] == 1.0


def test_wrong_total_and_missing_item():
    pred = {**TRUTH, "total": "11.00", "line_items": []}
    score = score_document(pred, TRUTH)
    assert not score.hits["total"] and not score.exact
    assert aggregate([score])["line_item_recall"] == 0.0


def test_failed_extraction_scores_zero():
    assert aggregate([score_document(None, TRUTH)])["field_accuracy"] < 0.2
