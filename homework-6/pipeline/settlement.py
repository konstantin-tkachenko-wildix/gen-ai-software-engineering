"""Stage 4 — settlement.

Computes the fee in the transaction's own currency, applies the fixed FX rate,
and produces the settled amount in USD.  Every value here is a ``Decimal`` built
from a string; a ``float`` literal in this module would be a defect.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from pipeline import config
from pipeline.audit import record_audit
from pipeline.envelope import read_message, write_message
from pipeline.validator import write_result

STAGE = "settlement"
NEXT_STAGE = "reporting"


def _bound_in_currency(bound_usd: Decimal, currency: str) -> Decimal:
    """Convert a USD-denominated fee bound into ``currency``."""
    return config.quantize_amount(
        bound_usd / config.rate_to_usd(currency), currency
    )


def settle_transaction(record: dict) -> dict:
    """Settle one screened record.

    Returns the fee, net, rate, settled amount and settlement currency, all as
    strings, or a rejection when the fee would consume the whole amount.
    """
    currency = record["currency"]
    transaction_type = record["transaction_type"]
    if transaction_type not in config.FEE_SCHEDULE:
        raise ValueError(
            f"transaction_type {transaction_type!r} has no fee schedule; it "
            "should have been rejected by the validator"
        )

    amount = Decimal(str(record["amount"]))
    schedule = config.FEE_SCHEDULE[transaction_type]
    rate = config.rate_to_usd(currency)

    fee = amount * schedule.rate
    minimum = _bound_in_currency(schedule.minimum, currency)
    maximum = _bound_in_currency(schedule.maximum, currency)
    if fee < minimum:
        fee = minimum
    if fee > maximum:
        fee = maximum
    fee = config.quantize_amount(fee, currency)

    if fee >= amount:
        return {
            "status": "REJECTED",
            "reason": f"fee {fee} {currency} exceeds the transaction amount",
            "fee": str(fee),
            "net": None,
            "rate": str(rate),
            "settled_amount": None,
            "settlement_currency": config.SETTLEMENT_CURRENCY,
        }

    net = config.quantize_amount(amount - fee, currency)
    settled_amount = config.quantize_amount(net * rate, config.SETTLEMENT_CURRENCY)
    return {
        "status": "SETTLED",
        "reason": None,
        "fee": str(fee),
        "net": str(net),
        "rate": str(rate),
        "settled_amount": str(settled_amount),
        "settlement_currency": config.SETTLEMENT_CURRENCY,
    }


def run_stage(shared_dir: Path, run_id: str) -> list[dict]:
    """Run settlement over ``shared/output/screened.json``."""
    shared_dir = Path(shared_dir)
    envelope = read_message(shared_dir / "output" / "screened.json")

    settled_records: list[dict] = []
    for record in envelope["data"]:
        outcome = settle_transaction(record)
        transaction_id = record["transaction_id"]
        details = {
            "amount": str(record["amount"]),
            "fee": outcome["fee"],
            "net": outcome["net"],
            "rate": outcome["rate"],
            "settled_amount": outcome["settled_amount"],
            "conversion": {
                "from": record["currency"],
                "to": config.SETTLEMENT_CURRENCY,
                "rate": outcome["rate"],
            },
        }

        if outcome["status"] == "REJECTED":
            record_audit(
                shared_dir, STAGE, transaction_id, "REJECTED", outcome["reason"], details
            )
            write_result(
                shared_dir,
                run_id,
                record,
                "REJECTED",
                STAGE,
                outcome["reason"],
                fee=outcome["fee"],
            )
            continue

        record_audit(shared_dir, STAGE, transaction_id, "SETTLED", None, details)
        write_result(
            shared_dir,
            run_id,
            record,
            "SETTLED",
            STAGE,
            None,
            fee=outcome["fee"],
            settled_amount=outcome["settled_amount"],
            settlement_currency=outcome["settlement_currency"],
        )
        merged = dict(record)
        merged.update(
            {
                "fee": outcome["fee"],
                "net": outcome["net"],
                "rate": outcome["rate"],
                "settled_amount": outcome["settled_amount"],
                "settlement_currency": outcome["settlement_currency"],
            }
        )
        settled_records.append(merged)

    write_message(
        shared_dir / "output" / "settled.json",
        STAGE,
        NEXT_STAGE,
        "settled_transactions",
        settled_records,
        shared_dir / "processing",
    )
    return settled_records
