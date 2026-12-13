"""Generate a labelled synthetic invoice dataset (digital PDFs + image-only scans).

Ground truth is what is PRINTED on the page. Documents with an injected arithmetic error
are labelled expected_audit_pass=false, so the benchmark can measure error detection too.
"""

from __future__ import annotations

import argparse
import json
import random
from decimal import Decimal
from pathlib import Path

from ..money import q

VENDORS = ["Northwind Traders Ltd", "Acme Industrial Supply Inc", "Blue Harbor Logistics LLC",
           "Kestrel Components GmbH", "Sunrise Packaging Co", "Orbit Office Supplies Pvt Ltd",
           "Granite Hardware Corp", "Lumen Electric Ltd"]
ITEMS = ["Hex bolt M8", "Steel bracket", "Cable tie pack", "Pallet wrap roll", "LED panel 40W",
         "Safety gloves (pair)", "Thermal label roll", "Copper fitting 22mm", "Shipping carton L",
         "Cordless drill bit set", "Warehouse tape 48mm", "Cleaning solvent 5L"]
CURRENCIES = ["USD", "USD", "EUR", "GBP", "INR"]
TAX_RATES = [Decimal("0"), Decimal("0.05"), Decimal("0.08"), Decimal("0.18"), Decimal("0.20")]


def build_invoice(rng: random.Random, index: int, error_rate: float) -> tuple[dict, bool]:
    items = []
    for name in rng.sample(ITEMS, rng.randint(2, 7)):
        qty = Decimal(rng.randint(1, 40))
        unit = Decimal(rng.randint(150, 48000)) / 100
        items.append({"description": name, "quantity": qty, "unit_price": q(unit),
                      "line_total": q(qty * q(unit))})
    subtotal = sum((i["line_total"] for i in items), Decimal("0"))
    tax = q(subtotal * rng.choice(TAX_RATES))
    total = subtotal + tax

    audit_pass = True
    if rng.random() < error_rate:
        audit_pass = False
        if rng.random() < 0.5:
            total += Decimal(rng.randint(5, 900)) / 100  # wrong grand total
        else:
            items[0]["line_total"] += Decimal(rng.randint(5, 900)) / 100  # wrong line total

    invoice = {
        "invoice_number": f"INV-2026-{1000 + index:04d}",
        "vendor": rng.choice(VENDORS),
        "invoice_date": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
        "currency": rng.choice(CURRENCIES),
        "po_number": f"PO-{rng.randint(1000, 9999)}" if rng.random() < 0.7 else None,
        "line_items": items,
        "subtotal": q(subtotal),
        "tax": tax,
        "total": q(total),
    }
    return invoice, audit_pass


def render_lines(inv: dict) -> list[str]:
    lines = ["INVOICE", f"Vendor: {inv['vendor']}", f"Invoice No: {inv['invoice_number']}",
             f"Invoice Date: {inv['invoice_date']}"]
    if inv["po_number"]:
        lines.append(f"PO Number: {inv['po_number']}")
    lines += [f"Currency: {inv['currency']}", "", "Description | Qty | Unit Price | Line Total"]
    for it in inv["line_items"]:
        lines.append(f"{it['description']} | {it['quantity']} | {it['unit_price']} | {it['line_total']}")
    lines += ["", f"Subtotal: {inv['subtotal']}", f"Tax: {inv['tax']}", f"Total: {inv['total']}"]
    return lines


def write_pdf(lines: list[str], path: Path, scan: bool, rotate: int = 0) -> None:
    import fitz  # PyMuPDF

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for line in lines:
        page.insert_text((50, y), line, fontsize=10.5)
        y += 18
    if scan:  # flatten to an image-only PDF so there is no text layer
        pix = page.get_pixmap(dpi=110)
        flat = fitz.open()
        flat_page = flat.new_page(width=595, height=842)
        flat_page.insert_image(flat_page.rect, pixmap=pix, rotate=rotate)
        flat.save(path)
        flat.close()
    else:
        doc.save(path)
    doc.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data/synthetic")
    parser.add_argument("--n", type=int, default=60)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--error-rate", type=float, default=0.15)
    parser.add_argument("--scan-fraction", type=float, default=0.25)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    truth: dict[str, dict] = {}

    for i in range(args.n):
        invoice, audit_pass = build_invoice(rng, i, args.error_rate)
        scan = rng.random() < args.scan_fraction
        rotate = rng.choice([0, 0, 0, 90, 270]) if scan else 0
        name = f"inv_{i:03d}.pdf"
        write_pdf(render_lines(invoice), out / name, scan=scan, rotate=rotate)
        truth[name] = {
            "variant": "scan" if scan else "digital",
            "rotation": rotate,
            "expected_audit_pass": audit_pass,
            "invoice": json.loads(json.dumps(invoice, default=str)),
        }

    (out / "truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")
    scans = sum(t["variant"] == "scan" for t in truth.values())
    bad = sum(not t["expected_audit_pass"] for t in truth.values())
    print(f"Wrote {args.n} invoices to {out}/ ({scans} scans, {bad} with injected math errors)")


if __name__ == "__main__":
    main()
