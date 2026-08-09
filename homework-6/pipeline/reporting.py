"""Stage 5 — reporting.

Aggregates the run from the terminal result files in ``shared/results/`` — not
from the intermediate stage outputs — and writes the run summary.  It never
changes a transaction's status.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from pipeline import config
from pipeline.audit import parse_iso_utc, record_audit
from pipeline.envelope import read_json, write_json_atomic

STAGE = "reporting"
SUMMARY_FILENAME = "run-summary.json"

_TWO_PLACES = Decimal("0.01")


def read_results(shared_dir: Path) -> list[dict]:
    """Read every terminal result record, sorted by transaction id."""
    results_dir = Path(shared_dir) / "results"
    if not results_dir.exists():
        return []
    records = [
        read_json(path)
        for path in sorted(results_dir.glob("*.json"))
        if path.name != SUMMARY_FILENAME
    ]
    records.sort(key=lambda record: str(record.get("transaction_id")))
    return records


def _decimal_or_none(value) -> Decimal | None:
    if value is None:
        return None
    try:
        parsed = Decimal(str(value))
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def _quantize_for(value: Decimal, currency: str | None) -> str:
    if currency in config.CURRENCIES:
        return str(config.quantize_amount(value, currency))
    return str(value.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP))


def build_summary(
    shared_dir: Path,
    run_id: str,
    started_at: str,
    finished_at: str,
    input_count: int,
    results: list[dict] | None = None,
) -> dict:
    """Build the run summary from the terminal result files.

    ``results`` may be passed by a caller that has already read them, so a
    10k-record run does not read every result file twice.
    """
    if results is None:
        results = read_results(shared_dir)

    counts_by_status: dict[str, int] = {"SETTLED": 0, "REJECTED": 0}
    counts_by_terminal_stage: dict[str, int] = {}
    counts_by_risk_band: dict[str, int] = {band: 0 for band in config.RISK_BANDS}
    totals_by_currency: dict[str, dict[str, object]] = {}
    settled_total = Decimal("0.00")
    rejections: list[dict] = []
    compliance_flagged: list[dict] = []

    currency_totals: dict[str, dict[str, Decimal | int]] = {}

    for record in results:
        status = record.get("status")
        counts_by_status[status] = counts_by_status.get(status, 0) + 1

        stage = record.get("terminal_stage")
        if stage:
            counts_by_terminal_stage[stage] = counts_by_terminal_stage.get(stage, 0) + 1

        band = record.get("risk_band")
        if band in counts_by_risk_band:
            counts_by_risk_band[band] += 1

        currency = record.get("currency")
        if currency:
            bucket = currency_totals.setdefault(
                str(currency),
                {"input_total": Decimal("0"), "settled_total_usd": Decimal("0"), "count": 0},
            )
            bucket["count"] = int(bucket["count"]) + 1
            amount = _decimal_or_none(record.get("amount"))
            if amount is not None:
                bucket["input_total"] = bucket["input_total"] + amount
            settled = _decimal_or_none(record.get("settled_amount"))
            if settled is not None:
                bucket["settled_total_usd"] = bucket["settled_total_usd"] + settled
                settled_total += settled

        if status == "REJECTED":
            rejections.append(
                {
                    "transaction_id": record.get("transaction_id"),
                    "stage": record.get("terminal_stage"),
                    "reason": record.get("reason"),
                }
            )

        flags = record.get("compliance_flags")
        if flags:
            compliance_flagged.append(
                {"transaction_id": record.get("transaction_id"), "flags": flags}
            )

    for currency, bucket in sorted(currency_totals.items()):
        totals_by_currency[currency] = {
            "input_total": _quantize_for(bucket["input_total"], currency),
            "settled_total_usd": str(
                bucket["settled_total_usd"].quantize(
                    _TWO_PLACES, rounding=ROUND_HALF_UP
                )
            ),
            "count": int(bucket["count"]),
        }

    rejections.sort(key=lambda entry: str(entry["transaction_id"]))
    compliance_flagged.sort(key=lambda entry: str(entry["transaction_id"]))

    # Built from the timedelta's integer components so no float is involved.
    duration = parse_iso_utc(finished_at) - parse_iso_utc(started_at)
    duration_total = (
        Decimal(duration.days) * Decimal(86400)
        + Decimal(duration.seconds)
        + Decimal(duration.microseconds) / Decimal(1000000)
    )
    duration_seconds = duration_total.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)

    return {
        "run_id": run_id,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_seconds": str(duration_seconds),
        "input_count": input_count,
        "counts_by_status": counts_by_status,
        "counts_by_terminal_stage": counts_by_terminal_stage,
        "counts_by_risk_band": counts_by_risk_band,
        "totals_by_currency": totals_by_currency,
        "settled_total_usd": str(
            settled_total.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
        ),
        "rejections": rejections,
        "compliance_flagged": compliance_flagged,
    }


def run_stage(
    shared_dir: Path,
    run_id: str,
    started_at: str,
    finished_at: str,
    input_count: int,
) -> dict:
    """Write ``shared/results/run-summary.json`` and audit the run.

    The file on disk holds exactly the specified summary shape.  The dict
    returned additionally carries the per-transaction ``results`` already read
    here, so the caller printing the run report does not read them a second
    time.
    """
    shared_dir = Path(shared_dir)
    results = read_results(shared_dir)
    summary = build_summary(
        shared_dir, run_id, started_at, finished_at, input_count, results
    )
    write_json_atomic(
        shared_dir / "results" / SUMMARY_FILENAME,
        summary,
        shared_dir / "processing",
    )
    record_audit(
        shared_dir,
        STAGE,
        "RUN",
        "PASSED",
        None,
        {
            "input_count": summary["input_count"],
            "counts_by_status": summary["counts_by_status"],
            "counts_by_terminal_stage": summary["counts_by_terminal_stage"],
            "counts_by_risk_band": summary["counts_by_risk_band"],
            "settled_total_usd": summary["settled_total_usd"],
        },
    )
    report = dict(summary)
    report["results"] = results
    return report
