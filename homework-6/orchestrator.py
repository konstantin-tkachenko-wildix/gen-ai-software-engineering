"""Pipeline entry point.

Prepares a clean ``shared/`` tree, loads the input into the stage-1 envelope,
runs the five stages in order, and prints a readable run report.  This is the
one place that knows the stage order.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import uuid
from pathlib import Path

from pipeline import compliance, fraud_detector, reporting, settlement, validator
from pipeline.audit import ensure_dir, reset_dir_cache, utc_now_iso_precise
from pipeline.envelope import write_message

SHARED_SUBDIRS = ("input", "processing", "output", "results", "audit")
STAGE_ORDER = ("validator", "fraud_detector", "compliance", "settlement", "reporting")


class InputError(Exception):
    """Raised when the input file is missing or is not a JSON list."""


def prepare_shared(shared_dir: Path) -> Path:
    """Delete and recreate ``shared/`` so a run is never contaminated."""
    shared_dir = Path(shared_dir)
    if shared_dir.exists():
        shutil.rmtree(shared_dir)
    for name in SHARED_SUBDIRS:
        (shared_dir / name).mkdir(parents=True, exist_ok=True)
    reset_dir_cache()
    for name in SHARED_SUBDIRS:
        ensure_dir(shared_dir / name)
    return shared_dir


def load_input(input_path: Path) -> list[dict]:
    """Read the input transactions, failing hard on anything malformed."""
    input_path = Path(input_path)
    if not input_path.exists():
        raise InputError(f"input file not found: {input_path}")
    try:
        with input_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except json.JSONDecodeError as exc:
        raise InputError(f"input file {input_path} is not valid JSON: {exc}") from exc
    if not isinstance(payload, list):
        raise InputError(f"input file {input_path} is not a JSON list")
    return payload


def run_pipeline(
    input_path: Path = Path("sample-transactions.json"),
    shared_dir: Path = Path("shared"),
) -> dict:
    """Run the whole pipeline and return the run summary."""
    run_id = str(uuid.uuid4())
    started_at = utc_now_iso_precise()

    records = load_input(input_path)
    shared_dir = prepare_shared(shared_dir)

    write_message(
        shared_dir / "input" / "transactions.json",
        "orchestrator",
        "validator",
        "raw_transactions",
        records,
        shared_dir / "processing",
    )

    # Each stage runs even when its predecessor produced no survivors: the
    # empty envelope round-trips and reporting still writes a summary.
    validator.run_stage(shared_dir, run_id)
    fraud_detector.run_stage(shared_dir, run_id)
    compliance.run_stage(shared_dir, run_id)
    settlement.run_stage(shared_dir, run_id)

    finished_at = utc_now_iso_precise()
    # The per-transaction rows ride along on the returned dict only; the summary
    # file on disk keeps exactly the shape the specification defines.
    return reporting.run_stage(
        shared_dir, run_id, started_at, finished_at, len(records)
    )


_COLUMNS = (
    ("Transaction", 14),
    ("Status", 10),
    ("Stage", 16),
    ("Risk", 6),
    ("Band", 10),
    ("Settled (USD)", 15),
    ("Reason", 60),
)


def _cell(value, width: int) -> str:
    text = "" if value is None else str(value)
    if len(text) > width:
        text = text[: width - 3] + "..."
    return text.ljust(width)


def print_report(summary: dict) -> None:
    """Print the run report to stdout.

    No account number and no description is ever printed.
    """
    header = "  ".join(_cell(name, width) for name, width in _COLUMNS).rstrip()
    rule = "-" * len(header)

    print()
    print("TRANSACTION PIPELINE RUN REPORT")
    print(f"run id: {summary.get('run_id')}")
    print(
        f"started: {summary.get('started_at')}  finished: {summary.get('finished_at')}"
        f"  duration: {summary.get('duration_seconds')}s"
    )
    print()
    print(header)
    print(rule)
    for record in summary.get("results", []):
        row = (
            record.get("transaction_id"),
            record.get("status"),
            record.get("terminal_stage"),
            record.get("risk_score"),
            record.get("risk_band"),
            record.get("settled_amount"),
            record.get("reason"),
        )
        print(
            "  ".join(
                _cell(value, width) for value, (_, width) in zip(row, _COLUMNS)
            ).rstrip()
        )
    print(rule)

    print()
    print(f"input records: {summary.get('input_count')}")
    print("counts by status:")
    for status, count in sorted(summary.get("counts_by_status", {}).items()):
        print(f"  {status:<10} {count}")
    print("counts by terminal stage:")
    for stage, count in sorted(summary.get("counts_by_terminal_stage", {}).items()):
        print(f"  {stage:<16} {count}")
    print("counts by risk band:")
    for band, count in summary.get("counts_by_risk_band", {}).items():
        print(f"  {band:<10} {count}")
    print(f"settled total: {summary.get('settled_total_usd')} USD")

    flagged = summary.get("compliance_flagged", [])
    print()
    if flagged:
        print("compliance flags:")
        for entry in flagged:
            print(f"  {entry['transaction_id']:<14} {', '.join(entry['flags'])}")
    else:
        print("compliance flags: none")

    rejections = summary.get("rejections", [])
    print()
    if rejections:
        print("rejections:")
        for entry in rejections:
            print(
                f"  {entry['transaction_id']:<14} [{entry['stage']}] {entry['reason']}"
            )
    else:
        print("rejections: none")
    print()


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.  Returns 0 on success, 1 on a bad input file."""
    parser = argparse.ArgumentParser(
        description="Run the transaction processing pipeline."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("sample-transactions.json"),
        help="path to the input transactions JSON list",
    )
    parser.add_argument(
        "--shared",
        type=Path,
        default=Path("shared"),
        help="path to the shared stage directory (regenerated on each run)",
    )
    args = parser.parse_args(argv)

    try:
        summary = run_pipeline(args.input, args.shared)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print_report(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
