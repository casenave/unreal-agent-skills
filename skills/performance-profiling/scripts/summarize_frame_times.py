"""Summarize an authorized, already exported CSV of frame durations."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics
import sys


def percentile(sorted_samples, p):
    index = (len(sorted_samples) - 1) * p
    lo = int(index)
    hi = min(lo + 1, len(sorted_samples) - 1)
    return sorted_samples[lo] + (sorted_samples[hi] - sorted_samples[lo]) * (index - lo)


def summarize(path, column, unit, warmup_rows=0, budget_ms=None):
    if warmup_rows < 0:
        raise ValueError("warmup rows must be nonnegative")
    if budget_ms is not None and (not math.isfinite(budget_ms) or budget_ms <= 0):
        raise ValueError("budget must be finite and positive")
    factor = {"ms": 1.0, "s": 1000.0, "us": 0.001}[unit]
    samples = []
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if not reader.fieldnames or reader.fieldnames.count(column) != 1:
            raise ValueError("column must occur exactly once in the CSV header")
        for i, row in enumerate(reader):
            if i < warmup_rows:
                continue
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"malformed CSV data row {i + 1}")
            try:
                duration = float(row[column]) * factor
            except (TypeError, ValueError):
                raise ValueError(f"invalid duration in data row {i + 1}") from None
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError(f"frame duration must be finite and positive (data row {i + 1})")
            samples.append(duration)
    if not samples:
        raise ValueError("no samples after warmup")
    samples.sort()
    result = {
        "count": len(samples),
        "excluded_warmup_rows": warmup_rows,
        "unit": "ms",
        "min": samples[0],
        "mean": statistics.mean(samples),
        "median": statistics.median(samples),
        "p95": percentile(samples, 0.95),
        "p99": percentile(samples, 0.99),
        "max": samples[-1],
    }
    if budget_ms is not None:
        count = sum(value > budget_ms for value in samples)
        result.update(budget_ms=budget_ms, over_budget_count=count,
                      over_budget_fraction=count / len(samples))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--column", required=True)
    parser.add_argument("--unit", required=True, choices=["ms", "s", "us"])
    parser.add_argument("--warmup-rows", type=int, default=0)
    parser.add_argument("--budget-ms", type=float)
    args = parser.parse_args()
    try:
        result = summarize(args.csv_path, args.column, args.unit,
                           args.warmup_rows, args.budget_ms)
        print(json.dumps(result, allow_nan=False, sort_keys=True))
    except (OSError, ValueError, UnicodeError, csv.Error, OverflowError) as error:
        print(f"Frame-time analysis failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
