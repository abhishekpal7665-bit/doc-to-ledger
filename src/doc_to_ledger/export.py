"""Write results as JSON, CSV and a formatted Excel workbook."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .ledger import ledger_entries
from .pipeline import OK, ProcessedDocument
from .reconcile import Finding

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def _num(value):
    return float(value)


def build_tables(results: list[ProcessedDocument], findings: list[Finding]) -> dict[str, list[list]]:
    invoices = [["Source", "Status", "Invoice No", "Vendor", "Date", "Currency", "PO",
                 "Subtotal", "Tax", "Total", "Issues"]]
    items = [["Invoice No", "Description", "Quantity", "Unit Price", "Line Total"]]
    ledger = [["Date", "Reference", "Account", "Debit", "Credit", "Memo"]]
    review = [["Source", "Status", "Issue"]]

    for r in results:
        issues = r.audit.messages + [i.message for i in r.grounding] + r.errors
        inv = r.invoice
        if inv:
            invoices.append([Path(r.source).name, r.status, inv.invoice_number, inv.vendor,
                             inv.invoice_date.isoformat(), inv.currency, inv.po_number or "",
                             _num(inv.subtotal), _num(inv.tax), _num(inv.total), len(issues)])
            for it in inv.line_items:
                items.append([inv.invoice_number, it.description, _num(it.quantity),
                              _num(it.unit_price), _num(it.line_total)])
            if r.status == OK:
                for line in ledger_entries(inv):
                    ledger.append([line.date, line.reference, line.account,
                                   _num(line.debit), _num(line.credit), line.memo])
        else:
            invoices.append([Path(r.source).name, r.status, "", "", "", "", "", "", "", "", len(issues)])
        for issue in issues:
            review.append([Path(r.source).name, r.status, issue])

    found = [["Severity", "Kind", "Invoice", "Message"]]
    found += [[f.severity, f.kind, f.invoice_number, f.message] for f in findings]

    ok = sum(r.status == OK for r in results)
    summary = [
        ["Metric", "Value"],
        ["Documents processed", len(results)],
        ["Clean (auto-approved)", ok],
        ["Needs review", sum(r.status == "needs_review" for r in results)],
        ["Failed", sum(r.status == "failed" for r in results)],
        ["Cross-document findings", len(findings)],
    ]
    return {"Summary": summary, "Invoices": invoices, "Line Items": items,
            "Ledger": ledger, "Findings": found, "Review Queue": review}


def write_outputs(results: list[ProcessedDocument], findings: list[Finding], out_dir: str | Path):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tables = build_tables(results, findings)

    (out / "results.json").write_text(
        json.dumps([r.to_dict() for r in results], indent=2), encoding="utf-8"
    )
    for name, filename in (("Invoices", "invoices.csv"), ("Line Items", "line_items.csv"),
                           ("Ledger", "ledger.csv"), ("Findings", "findings.csv")):
        with (out / filename).open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerows(tables[name])

    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, rows in tables.items():
        sheet = workbook.create_sheet(name)
        for row in rows:
            sheet.append(row)
        for cell in sheet[1]:
            cell.fill, cell.font = HEADER_FILL, HEADER_FONT
            cell.alignment = Alignment(horizontal="center")
        sheet.freeze_panes = "A2"
        for index, column in enumerate(sheet.columns, start=1):
            width = max(len(str(c.value)) if c.value is not None else 0 for c in column)
            sheet.column_dimensions[get_column_letter(index)].width = min(max(width + 2, 10), 70)
    workbook.save(out / "report.xlsx")
    return out
