"""Merge every results/*.json into one markdown comparison table."""

from __future__ import annotations

import json
from pathlib import Path


def _pct(value) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def build_table(results_dir: str | Path = "results") -> str:
    runs = [json.loads(p.read_text()) for p in sorted(Path(results_dir).glob("*.json"))]
    runs.sort(key=lambda r: r["summary"]["field_accuracy"], reverse=True)
    rows = [
        "| Run | Field acc. | Digital | Scan | Line-item F1 | Exact match | Error detection | "
        "False alarms | Docs/min |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        s = run["summary"]
        rows.append(
            f"| {run['name']} | {_pct(s['field_accuracy'])} | {_pct(s.get('field_accuracy_digital'))} "
            f"| {_pct(s.get('field_accuracy_scan'))} | {_pct(s['line_item_f1'])} "
            f"| {_pct(s['document_exact_match'])} | {_pct(s['error_detection_rate'])} "
            f"| {_pct(s['false_alarm_rate'])} | {s['docs_per_minute']:.1f} |"
        )
    return "\n".join(rows)


def main() -> None:
    print(build_table())


if __name__ == "__main__":
    main()
