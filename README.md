# doc-to-ledger

**Local-LLM invoice extraction where the model only transcribes and deterministic code does the accounting.**

Most "AI invoice parsers" trust the model's numbers. This pipeline doesn't. Every document passes through
four independent gates before it can reach a ledger:

| Gate | What it catches | Where |
|---|---|---|
| Schema validation | Bad dates, currencies, malformed numbers | `schemas.py` (Pydantic v2, `Decimal` money) |
| Math audit | Line, subtotal and total errors, 1-cent tolerance | `audit.py` (no LLM involved) |
| Grounding check | Numbers the model invented (not present in the source text) | `grounding.py` |
| Cross-document checks | Duplicates, PO overruns, unpaid / partial / over-payments | `reconcile.py` |

When a gate fails, the exact problem is fed back to the model for a retry. If it still fails, the document goes
to a **review queue**, never to the ledger. The model is instructed to copy arithmetic errors as printed, so a
vendor's bad invoice is flagged instead of being silently "fixed".

```
PDF / scan / image ──► reader ──► LLM (Ollama, local) ──► Pydantic ──► math audit ──► grounding
                                         ▲                                 │             │
                                         └──────── retry with feedback ◄───┴─────────────┘
                                                                           │
                              ok ──► ledger (balanced double-entry)        └─► needs_review queue
                              all docs ──► duplicates · PO limits · payment matching ──► Excel / CSV / JSON
```

Documents never leave your machine: extraction runs on a local Ollama model. Scans are handled by sending
page images to a vision-language model (`--vision`).

## Quick start

```bash
pip install -e ".[dev]"

# 1. Generate a labelled synthetic dataset (digital PDFs + image-only scans, some with injected math errors)
make dataset

# 2. Run the no-GPU baseline, to verify the pipeline end to end
make bench-rules

# 3. Run a real local model
ollama pull qwen2.5:14b
make bench-local

# 4. Process your own files
d2l process ./invoices -o out --extractor ollama --model qwen2.5:14b \
    --pos purchase_orders.json --payments payments.json
```

Outputs in `out/`: `report.xlsx` (Summary, Invoices, Line Items, Ledger, Findings, Review Queue),
plus `invoices.csv`, `line_items.csv`, `ledger.csv`, `findings.csv`, `results.json`.

`purchase_orders.json`: `[{"po_number": "PO-1001", "vendor": "Acme", "amount": "1200.00"}]`
`payments.json`: `[{"id": 1, "vendor": "Acme", "amount": "1200.00", "reference": "INV-2026-1001"}]`

## API

```bash
cp .env.example .env     # set D2L_WEBHOOK_SECRET
docker compose up        # api on :8000, Ollama with GPU passthrough
```

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness + active extractor |
| `POST /extract` | Multipart upload, returns the verified result |
| `POST /webhook` | JSON `{filename, content_base64}` with `X-Signature-256: sha256=<HMAC>` header. Same file is never processed twice (SHA-256 idempotency in SQLite) |

Make.com / n8n setup: compute `HMAC-SHA256(secret, raw_body)` and send it as `sha256=<hex>`.
Uploads are size-limited, only whitelisted extensions are accepted, and client filenames are never used as paths.

## Benchmark

`python -m doc_to_ledger.bench.run` scores an extractor against `truth.json` and reports:

- **Field accuracy** (invoice no., vendor, date, currency, PO, subtotal, tax, total), split by digital vs scan
- **Line-item precision / recall / F1** and **document exact-match rate**
- **Error detection rate**: of invoices with injected arithmetic errors, how many were flagged for review
- **False alarm rate**: of clean invoices, how many were wrongly flagged
- **Ungrounded rate**: documents where the model produced numbers not in the source
- **Docs per minute** and mean attempts per document

`make report` merges every run in `results/` into one table. Results below come from `make bench-*` on the
author's machine (Ryzen 9 9950X, RTX 5070 Ti 16 GB, 96 GB RAM). Re-run them yourself; nothing here is hand-edited.

| Run | Field acc. | Digital | Scan | Line-item F1 | Exact match | Error detection | False alarms | Docs/min |
|---|---|---|---|---|---|---|---|---|
| _run `make report` and paste here_ | | | | | | | | |

**Honest limitations**

- The bundled dataset is synthetic with a simple layout. Treat it as a regression suite, not proof of real-world
  accuracy. Add real (anonymised) or public invoices with hand-labelled ground truth to `data/` for a stronger claim.
- Grounding needs a text layer, so it is skipped for scans.
- The `rules` extractor only understands the synthetic layout. It is a floor for LLM results, not a product.

## Project layout

```
src/doc_to_ledger/
  money.py  schemas.py  audit.py  grounding.py  ledger.py  reconcile.py
  reader.py  pipeline.py  export.py  store.py  api.py  cli.py  config.py
  extractors/   base.py  ollama.py  rules.py
  bench/        generate.py  scoring.py  run.py  report.py
tests/          pure-logic tests + pipeline retry tests + signed-webhook API tests
```

## Roadmap

- Streamlit review screen to correct flagged documents
- Hand-labelled real-world test set and OCR fallback for scan grounding
- Multi-currency conversion and tax-ID validation

## Hire me

Need document extraction, scraping or API automation built and verified like this?
Find me on Upwork: **[add your profile link]**

MIT licensed.
