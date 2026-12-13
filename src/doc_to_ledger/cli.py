from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from .config import Settings
from .reader import SUPPORTED_SUFFIXES


def _collect(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(p for p in path.rglob("*") if p.suffix.lower() in SUPPORTED_SUFFIXES)


def cmd_process(args: argparse.Namespace) -> int:
    from .export import write_outputs
    from .extractors import build_extractor
    from .pipeline import Pipeline
    from .reconcile import find_duplicates, match_payments, match_purchase_orders

    settings = Settings.from_env()
    if args.extractor:
        settings = replace(settings, extractor=args.extractor)
    if args.model:
        settings = replace(settings, model=args.model)
    if args.vision:
        settings = replace(settings, use_vision=True)

    files = _collect(Path(args.input))
    if not files:
        print("No supported files found.", file=sys.stderr)
        return 1

    pipeline = Pipeline(build_extractor(settings), settings.max_retries, settings.use_vision)
    results = []
    for path in files:
        result = pipeline.process_path(path)
        results.append(result)
        print(f"[{result.status:<12}] {path.name}  ({result.attempts} attempt(s), {result.elapsed_s:.1f}s)")

    invoices = [r.invoice for r in results if r.invoice]
    findings = find_duplicates(invoices)
    if args.pos:
        findings += match_purchase_orders(invoices, json.loads(Path(args.pos).read_text()))
    if args.payments:
        findings += match_payments(invoices, json.loads(Path(args.payments).read_text()))

    out = write_outputs(results, findings, args.out)
    clean = sum(r.status == "ok" for r in results)
    print(f"\n{clean}/{len(results)} clean, {len(findings)} cross-document finding(s). Output: {out}/")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .api import create_app

    uvicorn.run(create_app(), host=args.host, port=args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="d2l", description="Document-to-ledger pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("process", help="Extract, audit and export a file or folder")
    p.add_argument("input")
    p.add_argument("-o", "--out", default="out")
    p.add_argument("--extractor", choices=["ollama", "rules"])
    p.add_argument("--model")
    p.add_argument("--vision", action="store_true", help="send page images to a VL model")
    p.add_argument("--pos", help="JSON list of purchase orders: po_number, vendor, amount")
    p.add_argument("--payments", help="JSON list of payments: id, vendor, amount, reference")
    p.set_defaults(func=cmd_process)

    s = sub.add_parser("serve", help="Run the FastAPI service")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
