from doc_to_ledger.extractors.base import DocumentContent
from doc_to_ledger.pipeline import FAILED, NEEDS_REVIEW, OK, Pipeline

TEXT = """Vendor: Acme
Invoice No: INV-001
Bolt | 10 | 1.25 | 12.50
Subtotal: 12.50
Tax: 1.00
Total: 13.50
"""

GOOD = {
    "invoice_number": "INV-001", "vendor": "Acme", "invoice_date": "2026-03-14",
    "line_items": [{"description": "Bolt", "quantity": 10, "unit_price": 1.25, "line_total": 12.5}],
    "subtotal": 12.5, "tax": 1.0, "total": 13.5,
}


class Scripted:
    """Returns a scripted sequence of answers and records the feedback it was given."""

    name = "scripted"

    def __init__(self, *answers):
        self.answers = list(answers)
        self.feedback: list[str | None] = []

    def extract(self, doc, feedback=None):
        self.feedback.append(feedback)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def doc():
    return DocumentContent("test.txt", TEXT, [], True)


def test_clean_extraction():
    result = Pipeline(Scripted(GOOD)).process_document(doc())
    assert result.status == OK and result.attempts == 1


def test_schema_error_triggers_retry_with_feedback():
    broken = {**GOOD, "invoice_date": "last tuesday"}
    extractor = Scripted(broken, GOOD)
    result = Pipeline(extractor).process_document(doc())
    assert result.status == OK and result.attempts == 2
    assert "invoice_date" in extractor.feedback[1]


def test_math_error_is_retried_then_sent_to_review():
    wrong = {**GOOD, "total": 99.0}
    extractor = Scripted(wrong, {**wrong, "total": 98.0}, {**wrong, "total": 97.0})
    result = Pipeline(extractor, max_retries=2).process_document(doc())
    assert result.status == NEEDS_REVIEW and result.attempts == 3
    assert result.audit.issues


def test_hallucinated_number_is_caught_by_grounding():
    invented = {**GOOD, "total": 14.5, "tax": 2.0}  # consistent math, but not in the document
    result = Pipeline(Scripted(invented, invented), max_retries=1).process_document(doc())
    assert result.status == NEEDS_REVIEW
    assert result.grounding


def test_identical_answers_stop_early():
    wrong = {**GOOD, "total": 99.0}
    result = Pipeline(Scripted(wrong, wrong), max_retries=5).process_document(doc())
    assert result.attempts == 2


def test_backend_error_fails_gracefully():
    result = Pipeline(Scripted(RuntimeError("ollama down"))).process_document(doc())
    assert result.status == FAILED and "ollama down" in result.errors[0]
