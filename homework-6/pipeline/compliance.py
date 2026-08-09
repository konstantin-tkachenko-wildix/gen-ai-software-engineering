"""Stage 3 — regulatory screening.

Unlike the other stages this one evaluates the whole batch at once, because
detecting a structuring pattern requires comparing transactions that share a
source account.  All flags are accumulated before any decision is taken, so a
rejected transaction still leaves its flags in the audit trail.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from pipeline import config
from pipeline.audit import mask_account, record_audit
from pipeline.envelope import read_message, write_message
from pipeline.validator import write_result

STAGE = "compliance"
NEXT_STAGE = "settlement"

FLAG_CTR = "ctr_reporting_required"
FLAG_STRUCTURING = "possible_structuring"
FLAG_STRUCTURING_PATTERN = "structuring_pattern"
FLAG_RESTRICTED = "restricted_destination"


def screen_batch(records: list[dict]) -> list[dict]:
    """Screen a whole batch, returning one decision per record in input order."""
    low, high = config.STRUCTURING_BAND_USD

    in_band: list[bool] = []
    amounts: list[Decimal] = []
    for record in records:
        amount_usd = Decimal(str(record["amount_usd"]))
        amounts.append(amount_usd)
        in_band.append(low <= amount_usd < high)

    # Group the structuring-band records by source account.  Two or more from
    # the same account is a pattern; one is not.
    grouped: dict[str, list[int]] = defaultdict(list)
    for index, record in enumerate(records):
        if in_band[index]:
            grouped[str(record.get("source_account"))].append(index)
    pattern_groups = {
        account: indexes for account, indexes in grouped.items() if len(indexes) >= 2
    }
    pattern_index_to_account = {
        index: account
        for account, indexes in pattern_groups.items()
        for index in indexes
    }

    decisions: list[dict] = []
    for index, record in enumerate(records):
        flags: list[str] = []
        reason: str | None = None

        if amounts[index] >= config.CTR_THRESHOLD_USD:
            flags.append(FLAG_CTR)
        if in_band[index]:
            flags.append(FLAG_STRUCTURING)

        if index in pattern_index_to_account:
            account = pattern_index_to_account[index]
            flags.append(FLAG_STRUCTURING_PATTERN)
            count = len(pattern_groups[account])
            reason = (
                f"structuring pattern: {count} transactions from source account "
                f"{mask_account(account)} fall in the 1000.00 band below the "
                "10000.00 reporting threshold"
            )

        if record.get("destination_account") in config.RESTRICTED_DESTINATIONS:
            flags.append(FLAG_RESTRICTED)
            # The restricted-destination reason wins when both fire; both flags
            # are retained.
            reason = (
                f"destination account "
                f"{mask_account(record.get('destination_account'))} is on the "
                "restricted-destination list"
            )

        decisions.append(
            {
                "transaction_id": record.get("transaction_id"),
                "status": "REJECTED" if reason else "PASSED",
                "flags": flags,
                "reason": reason,
            }
        )
    return decisions


def run_stage(shared_dir: Path, run_id: str) -> list[dict]:
    """Run compliance screening over ``shared/output/scored.json``."""
    shared_dir = Path(shared_dir)
    envelope = read_message(shared_dir / "output" / "scored.json")
    records = envelope["data"]
    decisions = screen_batch(records)

    survivors: list[dict] = []
    for record, decision in zip(records, decisions):
        screened = dict(record)
        screened["compliance_flags"] = decision["flags"]
        details = {
            "amount_usd": record.get("amount_usd"),
            "flags": decision["flags"],
            "ctr_threshold_usd": str(config.CTR_THRESHOLD_USD),
            "structuring_band_usd": [
                str(config.STRUCTURING_BAND_USD[0]),
                str(config.STRUCTURING_BAND_USD[1]),
            ],
        }
        transaction_id = record["transaction_id"]

        if decision["status"] == "REJECTED":
            record_audit(
                shared_dir,
                STAGE,
                transaction_id,
                "REJECTED",
                decision["reason"],
                details,
            )
            write_result(
                shared_dir, run_id, screened, "REJECTED", STAGE, decision["reason"]
            )
            continue

        if decision["flags"]:
            record_audit(
                shared_dir,
                STAGE,
                transaction_id,
                "FLAGGED",
                f"compliance flags: {', '.join(decision['flags'])}",
                details,
            )
        else:
            record_audit(shared_dir, STAGE, transaction_id, "PASSED", None, details)
        survivors.append(screened)

    write_message(
        shared_dir / "output" / "screened.json",
        STAGE,
        NEXT_STAGE,
        "screened_transactions",
        survivors,
        shared_dir / "processing",
    )
    return survivors
