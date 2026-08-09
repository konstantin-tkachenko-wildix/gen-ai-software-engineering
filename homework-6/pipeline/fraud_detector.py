"""Stage 2 — fraud scoring.

Additive integer scoring from the named rules in ``config.RISK_POINTS``.  Every
rule that fires is written to the audit trail so the score is reconstructable
without re-reading the payload.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pipeline import config
from pipeline.audit import record_audit
from pipeline.envelope import read_message, write_message
from pipeline.validator import write_result

STAGE = "fraud_detector"
NEXT_STAGE = "compliance"


def _hour_utc(timestamp: str) -> int:
    return datetime.fromisoformat(str(timestamp)[:-1] + "+00:00").hour


def score_transaction(record: dict) -> dict:
    """Score one validated record.

    Returns ``{"score": int, "band": str, "rules_fired": [{"rule", "points"}]}``.
    """
    amount_usd = Decimal(str(record["amount_usd"]))
    metadata = record.get("metadata") or {}
    rules_fired: list[dict] = []

    def fire(rule: str) -> None:
        rules_fired.append({"rule": rule, "points": config.RISK_POINTS[rule]})

    # High-value tiers are mutually exclusive: at most one fires.
    if amount_usd >= config.HIGH_VALUE_TIER_3_USD:
        fire("high_value_tier_3")
    elif amount_usd >= config.HIGH_VALUE_TIER_2_USD:
        fire("high_value_tier_2")
    elif amount_usd >= config.HIGH_VALUE_TIER_1_USD:
        fire("high_value_tier_1")

    low, high = config.STRUCTURING_BAND_USD
    if low <= amount_usd < high:
        fire("near_threshold")

    hour = _hour_utc(record["timestamp"])
    if config.UNUSUAL_HOUR_START <= hour < config.UNUSUAL_HOUR_END:
        fire("unusual_timing")

    if metadata.get("country") != config.DOMESTIC_COUNTRY:
        fire("cross_border")

    channel = metadata.get("channel")
    if channel == "api":
        fire("channel_api")
    elif channel == "online":
        fire("channel_online")

    score = sum(entry["points"] for entry in rules_fired)
    score = max(0, min(100, score))
    return {"score": score, "band": config.band_for_score(score), "rules_fired": rules_fired}


def run_stage(shared_dir: Path, run_id: str) -> list[dict]:
    """Run fraud scoring over ``shared/output/validated.json``."""
    shared_dir = Path(shared_dir)
    envelope = read_message(shared_dir / "output" / "validated.json")

    survivors: list[dict] = []
    for record in envelope["data"]:
        assessment = score_transaction(record)
        scored = dict(record)
        scored["risk_score"] = assessment["score"]
        scored["risk_band"] = assessment["band"]

        details = {
            "amount_usd": record.get("amount_usd"),
            "risk_score": assessment["score"],
            "risk_band": assessment["band"],
            "rules_fired": assessment["rules_fired"],
        }
        transaction_id = record["transaction_id"]
        band = assessment["band"]

        if band == "CRITICAL":
            reason = (
                f"fraud score {assessment['score']} is in band CRITICAL (>= 80)"
            )
            record_audit(shared_dir, STAGE, transaction_id, "REJECTED", reason, details)
            write_result(shared_dir, run_id, scored, "REJECTED", STAGE, reason)
            continue

        if band == "HIGH":
            record_audit(
                shared_dir,
                STAGE,
                transaction_id,
                "FLAGGED",
                f"risk band HIGH: score {assessment['score']}",
                details,
            )
        else:
            record_audit(shared_dir, STAGE, transaction_id, "PASSED", None, details)
        survivors.append(scored)

    write_message(
        shared_dir / "output" / "scored.json",
        STAGE,
        NEXT_STAGE,
        "scored_transactions",
        survivors,
        shared_dir / "processing",
    )
    return survivors
