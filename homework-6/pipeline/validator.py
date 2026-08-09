"""Stage 1 — validation.

Applies the ten ordered validation rules, rejecting on the first failure, and
emits survivors with a computed ``amount_usd`` so no later stage re-derives it.

This module also owns :func:`write_result`, the single writer of terminal result
files, because every stage needs it and the masking rules must be applied once.

Running this module directly performs a strictly read-only dry run:
``python pipeline/validator.py --dry-run [input-file]``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

if __package__ in (None, ""):  # executed as `python pipeline/validator.py`
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import config
from pipeline.audit import mask_account, record_audit, utc_now_iso
from pipeline.envelope import write_json_atomic, write_message, read_message

STAGE = "validator"
NEXT_STAGE = "fraud_detector"

_ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_ISO_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")

RESULT_FIELDS = (
    "transaction_id",
    "run_id",
    "status",
    "terminal_stage",
    "reason",
    "currency",
    "amount",
    "amount_usd",
    "fee",
    "settled_amount",
    "settlement_currency",
    "risk_score",
    "risk_band",
    "compliance_flags",
    "source_account_masked",
    "destination_account_masked",
    "processed_at",
)


def _field_value(record: dict, field: str):
    """Read a required field, supporting the ``metadata.<key>`` dotted form."""
    if "." in field:
        parent, child = field.split(".", 1)
        container = record.get(parent)
        if not isinstance(container, dict):
            return None
        return container.get(child)
    return record.get(field)


def _is_missing(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _decimal_places(value: Decimal) -> int:
    exponent = value.as_tuple().exponent
    return -exponent if isinstance(exponent, int) and exponent < 0 else 0


def _parse_utc_timestamp(value: str) -> datetime | None:
    """Parse an ISO 8601 UTC timestamp that must end in ``Z``."""
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(None):
        return None
    return parsed


def validate_transaction(record: dict) -> dict:
    """Validate one raw record against rules 1-10, stopping at the first failure.

    Returns ``{"status": "PASSED"|"REJECTED", "reason": str|None,
    "record": dict}``.  On pass the record is the input plus ``amount_usd``.
    """
    # Rule 1 — required fields
    for field in config.REQUIRED_FIELDS:
        if _is_missing(_field_value(record, field)):
            return {
                "status": "REJECTED",
                "reason": f"missing_required_field: {field}",
                "record": record,
            }

    raw_amount = record["amount"]
    currency = record["currency"]

    # Rule 2 — amount parses as a decimal
    try:
        amount = Decimal(str(raw_amount))
    except InvalidOperation:
        return {
            "status": "REJECTED",
            "reason": f'amount "{raw_amount}" is not a valid decimal number',
            "record": record,
        }
    if not amount.is_finite():
        return {
            "status": "REJECTED",
            "reason": f'amount "{raw_amount}" is not a valid decimal number',
            "record": record,
        }

    # Rule 3 — strictly positive
    if amount <= 0:
        return {
            "status": "REJECTED",
            "reason": f"amount {raw_amount} must be greater than zero",
            "record": record,
        }

    # Rule 4 — decimal places within the currency's minor unit.  Only
    # applicable when the currency is recognised; an unrecognised code is
    # caught by rules 5/6 immediately below.
    if isinstance(currency, str) and currency in config.CURRENCIES:
        minor_unit = config.currency_spec(currency).minor_unit
        if _decimal_places(amount) > minor_unit:
            return {
                "status": "REJECTED",
                "reason": (
                    f"amount {raw_amount} has more decimal places than the "
                    f"minor unit of {currency} ({minor_unit})"
                ),
                "record": record,
            }

    # Rule 5 — well-formed ISO 4217
    if not isinstance(currency, str) or not _ISO_CURRENCY_RE.match(currency):
        return {
            "status": "REJECTED",
            "reason": f'currency "{currency}" is not a well-formed ISO 4217 code',
            "record": record,
        }

    # Rule 6 — on the allow-list
    if currency not in config.CURRENCIES:
        return {
            "status": "REJECTED",
            "reason": f"currency {currency} is not a recognised ISO 4217 code",
            "record": record,
        }

    # Rule 7 — ISO 8601 UTC timestamp ending in Z
    timestamp = record["timestamp"]
    if _parse_utc_timestamp(timestamp) is None:
        return {
            "status": "REJECTED",
            "reason": (
                f'timestamp "{timestamp}" is not an ISO 8601 UTC timestamp '
                "ending in Z"
            ),
            "record": record,
        }

    # Rule 8 — recognised transaction type
    transaction_type = record["transaction_type"]
    if transaction_type not in config.TRANSACTION_TYPES:
        return {
            "status": "REJECTED",
            "reason": (
                f'transaction_type "{transaction_type}" is not a recognised '
                "transaction type"
            ),
            "record": record,
        }

    # Rule 9 — recognised channel
    channel = record["metadata"]["channel"]
    if channel not in config.CHANNELS:
        return {
            "status": "REJECTED",
            "reason": f'metadata.channel "{channel}" is not a recognised channel',
            "record": record,
        }

    # Rule 10 — ISO 3166-1 alpha-2 country
    country = record["metadata"]["country"]
    if not isinstance(country, str) or not _ISO_COUNTRY_RE.match(country):
        return {
            "status": "REJECTED",
            "reason": (
                f'metadata.country "{country}" is not a two-letter ISO 3166-1 '
                "alpha-2 code"
            ),
            "record": record,
        }

    passed = dict(record)
    passed["amount"] = str(raw_amount)
    passed["amount_usd"] = str(config.to_usd(amount, currency))
    return {"status": "PASSED", "reason": None, "record": passed}


def result_path(shared_dir: Path, transaction_id: str) -> Path:
    """Path of the terminal result file for ``transaction_id``."""
    return Path(shared_dir) / "results" / f"{transaction_id}.json"


def write_result(
    shared_dir: Path,
    run_id: str,
    record: dict,
    status: str,
    terminal_stage: str,
    reason: str | None,
    **extra,
) -> Path:
    """Write the terminal result file for ``record``.

    Account numbers are masked and ``description`` is never written, because
    ``shared/results/`` is what the web API and the MCP server serve outward.
    """
    shared_dir = Path(shared_dir)
    transaction_id = record.get("transaction_id")
    if _is_missing(transaction_id):
        # A record that failed rule 1 on transaction_id still needs a terminal
        # file — it is never silently dropped.
        transaction_id = f"UNIDENTIFIED-{uuid.uuid4().hex[:8]}"

    amount = record.get("amount")
    payload = {
        "transaction_id": transaction_id,
        "run_id": run_id,
        "status": status,
        "terminal_stage": terminal_stage,
        "reason": reason,
        "currency": record.get("currency"),
        "amount": None if amount is None else str(amount),
        "amount_usd": record.get("amount_usd"),
        "fee": None,
        "settled_amount": None,
        "settlement_currency": config.SETTLEMENT_CURRENCY,
        "risk_score": record.get("risk_score"),
        "risk_band": record.get("risk_band"),
        "compliance_flags": record.get("compliance_flags"),
        "source_account_masked": mask_account(record.get("source_account")),
        "destination_account_masked": mask_account(record.get("destination_account")),
        "processed_at": utc_now_iso(),
    }
    payload.update({key: value for key, value in extra.items() if key in RESULT_FIELDS})
    return write_json_atomic(
        result_path(shared_dir, transaction_id),
        payload,
        shared_dir / "processing",
    )


def run_stage(shared_dir: Path, run_id: str) -> list[dict]:
    """Run the validation stage over ``shared/input/transactions.json``."""
    shared_dir = Path(shared_dir)
    envelope = read_message(shared_dir / "input" / "transactions.json")

    survivors: list[dict] = []
    for record in envelope["data"]:
        outcome = validate_transaction(record)
        transaction_id = record.get("transaction_id") or "UNIDENTIFIED"
        if outcome["status"] == "PASSED":
            passed = outcome["record"]
            record_audit(
                shared_dir,
                STAGE,
                transaction_id,
                "PASSED",
                None,
                {
                    "currency": passed.get("currency"),
                    "amount": passed.get("amount"),
                    "amount_usd": passed.get("amount_usd"),
                    "conversion": {
                        "from": passed.get("currency"),
                        "to": config.SETTLEMENT_CURRENCY,
                        "rate": str(config.rate_to_usd(passed["currency"])),
                    },
                },
            )
            survivors.append(passed)
        else:
            record_audit(
                shared_dir,
                STAGE,
                transaction_id,
                "REJECTED",
                outcome["reason"],
                {
                    "currency": record.get("currency"),
                    "amount": None
                    if record.get("amount") is None
                    else str(record.get("amount")),
                },
            )
            write_result(
                shared_dir,
                run_id,
                record,
                "REJECTED",
                STAGE,
                outcome["reason"],
            )

    write_message(
        shared_dir / "output" / "validated.json",
        STAGE,
        NEXT_STAGE,
        "validated_transactions",
        survivors,
        shared_dir / "processing",
    )
    return survivors


# --------------------------------------------------------------------------
# Read-only dry run.
#
# This is the surface the /validate-transactions skill calls.  Nothing below
# creates or writes shared/, emits an audit record, or writes a result file:
# a skill that mutates state while claiming to inspect it is a defect.
# --------------------------------------------------------------------------

DEFAULT_DRY_RUN_INPUT = Path("sample-transactions.json")

_DRY_RUN_COLUMNS = (
    ("Transaction", 14),
    ("Amount", 16),
    ("Cur", 5),
    ("Result", 8),
    ("Reason", 70),
)


class DryRunInputError(Exception):
    """The dry-run input file is missing or is not a JSON array."""


def _read_input_records(input_path: Path) -> list:
    """Read the input transactions without touching anything else on disk."""
    input_path = Path(input_path)
    if not input_path.is_file():
        raise DryRunInputError(f"input file not found: {input_path}")
    try:
        with input_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except json.JSONDecodeError as exc:
        raise DryRunInputError(
            f"input file {input_path} is not valid JSON: {exc}"
        ) from exc
    if not isinstance(payload, list):
        raise DryRunInputError(f"input file {input_path} is not a JSON array")
    return payload


def dry_run(input_path: Path = DEFAULT_DRY_RUN_INPUT) -> dict:
    """Validate every record in ``input_path`` and return the tally.

    Pure inspection: it reads the input file and nothing else, and writes
    nothing at all.  Returns ``{"total", "valid", "invalid", "rows"}`` where
    each row is ``{transaction_id, amount, currency, result, reason}``.
    """
    records = _read_input_records(input_path)

    rows: list[dict] = []
    valid = 0
    for record in records:
        if not isinstance(record, dict):
            rows.append(
                {
                    "transaction_id": "",
                    "amount": "",
                    "currency": "",
                    "result": "INVALID",
                    "reason": "record is not a JSON object",
                }
            )
            continue
        outcome = validate_transaction(record)
        is_valid = outcome["status"] == "PASSED"
        valid += 1 if is_valid else 0
        amount = record.get("amount")
        rows.append(
            {
                "transaction_id": record.get("transaction_id") or "",
                "amount": "" if amount is None else str(amount),
                "currency": record.get("currency") or "",
                "result": "VALID" if is_valid else "INVALID",
                # No reason string carries an account number; account values
                # reaching a reason are masked by validate_transaction.
                "reason": outcome["reason"] or "",
            }
        )

    return {
        "total": len(rows),
        "valid": valid,
        "invalid": len(rows) - valid,
        "rows": rows,
    }


def _dry_run_cell(value, width: int) -> str:
    text = "" if value is None else str(value)
    if len(text) > width:
        text = text[: width - 3] + "..."
    return text.ljust(width)


def print_dry_run(report: dict, input_path: Path) -> None:
    """Print the dry-run table and counts.  No account number is printed."""
    header = "  ".join(
        _dry_run_cell(name, width) for name, width in _DRY_RUN_COLUMNS
    ).rstrip()
    rule = "-" * len(header)

    print()
    print(f"VALIDATION DRY RUN (read-only) - {input_path}")
    print()
    print(header)
    print(rule)
    for row in report["rows"]:
        values = (
            row["transaction_id"],
            row["amount"],
            row["currency"],
            row["result"],
            row["reason"],
        )
        print(
            "  ".join(
                _dry_run_cell(value, width)
                for value, (_, width) in zip(values, _DRY_RUN_COLUMNS)
            ).rstrip()
        )
    print(rule)
    print()
    print(f"total:   {report['total']}")
    print(f"valid:   {report['valid']}")
    print(f"invalid: {report['invalid']}")
    print()


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Returns 0 when every record is valid, 1 when any record is invalid, and 2
    when the input file is missing or is not a JSON array.
    """
    parser = argparse.ArgumentParser(
        prog="pipeline/validator.py",
        description="Validate transactions without writing anything.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="inspect the input read-only (the only supported mode)",
    )
    parser.add_argument(
        "input_file",
        nargs="?",
        type=Path,
        default=DEFAULT_DRY_RUN_INPUT,
        help=f"input transactions JSON array (default: {DEFAULT_DRY_RUN_INPUT})",
    )
    args = parser.parse_args(argv)

    if not args.dry_run:
        print("error: --dry-run is required", file=sys.stderr)
        return 2

    try:
        report = dry_run(args.input_file)
    except DryRunInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print_dry_run(report, args.input_file)
    return 1 if report["invalid"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
