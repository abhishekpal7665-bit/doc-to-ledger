"""Run an extractor over a labelled dataset and write a reproducible results file."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

from ..config import Settings
from ..extractors import build_extractor
from ..pipeline import FAILED, NEEDS_REVIEW, OK, Pipeline
from .scoring import aggregate, score_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/synthetic")
    parser.add_argument("--extractor", choices=["ollama", "rules"], default="rules")
    parser.add_argument("--model", default=None)
    parser.add_argument("--vision", action="store_true")
    parser.add_argument("--name", required=True, help="label for this run, e.g. qwen2.5-14b")
    parser.add_argument("--out", default="results")
    parser.add_argument("--min-field-accuracy", type=float, default=None,
                        help="exit non-zero if overall field accuracy is lower (for CI)")
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    settings = replace(settings, extractor=args.extractor, use_vision=args.vision)
    if args.model:
        settings = replace(settings, model=args.model)

    data = Path(args.data)
    truth = json.loads((data / "truth.json").read_text(encoding="utf-8"))
    pipeline = Pipeline(build_extractor(settings), settings.max_retries, settings.use_vision)

    scores, documents = [], []
    hallucinated = detected = bad = false_alarm = clean = 0
    started = time.perf_counter()

    for filename, label in truth.items():
        result = pipeline.process_path(data / filename)
        pred = result.invoice.model_dump(mode="json") if result.invoice else None
        scores.append(score_document(pred, label["invoice"]))

        flagged = result.status == NEEDS_REVIEW
        if label["expected_audit_pass"]:
            clean += 1
            false_alarm += flagged
        else:
            bad += 1  # a failed extraction is not a detection
            detected += flagged
        hallucinated += any(i.code.startswith("UNGROUNDED") for i in result.grounding)
        documents.append({"file": filename, "variant": label["variant"], **result.to_dict()})

    wall = time.perf_counter() - started
    n = len(truth)
    summary = {
        **aggregate(scores),
        "documents": n,
        "status_ok": sum(d["status"] == OK for d in documents) / n,
        "status_failed": sum(d["status"] == FAILED for d in documents) / n,
        "error_detection_rate": detected / bad if bad else None,
        "false_alarm_rate": false_alarm / clean if clean else None,
        "ungrounded_doc_rate": hallucinated / n,
        "docs_per_minute": n / wall * 60,
        "mean_attempts": sum(d["attempts"] for d in documents) / n,
    }
    for variant in ("digital", "scan"):
        idx = [i for i, d in enumerate(documents) if d["variant"] == variant]
        if idx:
            summary[f"field_accuracy_{variant}"] = aggregate([scores[i] for i in idx])["field_accuracy"]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    payload = {"name": args.name, "extractor": pipeline.extractor.name, "summary": summary,
               "documents": documents}
    (out / f"{args.name}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"{args.name}: field accuracy {summary['field_accuracy']:.1%}, "
          f"exact match {summary['document_exact_match']:.1%}, "
          f"{summary['docs_per_minute']:.1f} docs/min -> {out / (args.name + '.json')}")

    if args.min_field_accuracy is not None and summary["field_accuracy"] < args.min_field_accuracy:
        print("Field accuracy below threshold", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
