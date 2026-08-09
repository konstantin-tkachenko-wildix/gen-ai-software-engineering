"""Tests for pipeline.compliance — regulatory screening.

Tests the Mid-Level Objective: compliance flags are applied across the batch,
and structuring patterns are detected from multiple records.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from pipeline.compliance import screen_batch, run_stage
from pipeline.envelope import write_message, read_message


class TestScreenBatchCTRReporting:
    """Test CTR reporting flag (amount >= 10000)."""

    def test_ctr_exactly_10000(self):
        """Amount exactly 10000 triggers ctr_reporting_required flag."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "10000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "ctr_reporting_required" in decisions[0]["flags"]
        assert decisions[0]["status"] == "PASSED"  # Flag, not rejection

    def test_ctr_above_10000(self):
        """Amount > 10000 triggers ctr_reporting_required flag."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "10000.01",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "ctr_reporting_required" in decisions[0]["flags"]

    def test_ctr_just_under_10000(self):
        """Amount just under 10000 (9999.99) does not trigger CTR."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "9999.99",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "ctr_reporting_required" not in decisions[0]["flags"]

    def test_ctr_is_flag_not_rejection(self):
        """CTR is a flag, never a rejection."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "50000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 60,
                "risk_band": "HIGH",
            }
        ]
        decisions = screen_batch(records)
        assert decisions[0]["status"] == "PASSED"  # Not rejected
        assert "ctr_reporting_required" in decisions[0]["flags"]


class TestScreenBatchStructuring:
    """Test structuring band flags and pattern detection."""

    def test_possible_structuring_9999_99(self):
        """Amount 9999.99 is in structuring band [9000, 10000)."""
        records = [
            {
                "transaction_id": "TXN003",
                "amount_usd": "9999.99",
                "source_account": "ACC-1003",
                "destination_account": "ACC-9999",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "possible_structuring" in decisions[0]["flags"]

    def test_possible_structuring_exactly_9000(self):
        """Amount exactly 9000 is in structuring band."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "9000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 35,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "possible_structuring" in decisions[0]["flags"]

    def test_possible_structuring_just_under_9000(self):
        """Amount 8999.99 is not in structuring band."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "8999.99",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 35,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "possible_structuring" not in decisions[0]["flags"]

    def test_possible_structuring_at_boundary_10000(self):
        """Amount exactly 10000 is not in structuring band [9000, 10000)."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "10000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "possible_structuring" not in decisions[0]["flags"]

    def test_structuring_pattern_two_from_same_account(self):
        """Two transactions from same account in structuring band are rejected."""
        records = [
            {
                "transaction_id": "TXN001",
                "amount_usd": "9500.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 15,
                "risk_band": "LOW",
            },
            {
                "transaction_id": "TXN002",
                "amount_usd": "9200.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2002",
                "risk_score": 15,
                "risk_band": "LOW",
            },
        ]
        decisions = screen_batch(records)
        assert decisions[0]["status"] == "REJECTED"
        assert decisions[1]["status"] == "REJECTED"
        assert "structuring_pattern" in decisions[0]["flags"]
        assert "structuring_pattern" in decisions[1]["flags"]

    def test_structuring_pattern_one_from_account_not_pattern(self):
        """One transaction in structuring band is a flag, not a pattern."""
        records = [
            {
                "transaction_id": "TXN001",
                "amount_usd": "9500.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 15,
                "risk_band": "LOW",
            }
        ]
        decisions = screen_batch(records)
        assert decisions[0]["status"] == "PASSED"
        assert "structuring_pattern" not in decisions[0]["flags"]
        assert "possible_structuring" in decisions[0]["flags"]

    def test_structuring_pattern_three_from_account(self):
        """Three transactions from same account in band are all rejected."""
        records = [
            {
                "transaction_id": "TXN001",
                "amount_usd": "9500.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 15,
                "risk_band": "LOW",
            },
            {
                "transaction_id": "TXN002",
                "amount_usd": "9200.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2002",
                "risk_score": 15,
                "risk_band": "LOW",
            },
            {
                "transaction_id": "TXN003",
                "amount_usd": "9800.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2003",
                "risk_score": 15,
                "risk_band": "LOW",
            },
        ]
        decisions = screen_batch(records)
        for decision in decisions:
            assert decision["status"] == "REJECTED"

    def test_structuring_pattern_message_includes_count(self):
        """Structuring pattern rejection reason includes count."""
        records = [
            {
                "transaction_id": "TXN001",
                "amount_usd": "9500.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 15,
                "risk_band": "LOW",
            },
            {
                "transaction_id": "TXN002",
                "amount_usd": "9200.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2002",
                "risk_score": 15,
                "risk_band": "LOW",
            },
        ]
        decisions = screen_batch(records)
        reason = decisions[0]["reason"]
        assert "2 transactions" in reason

    def test_structuring_pattern_reason_masked(self):
        """Structuring pattern reason masks the source account."""
        records = [
            {
                "transaction_id": "TXN001",
                "amount_usd": "9500.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 15,
                "risk_band": "LOW",
            },
            {
                "transaction_id": "TXN002",
                "amount_usd": "9200.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2002",
                "risk_score": 15,
                "risk_band": "LOW",
            },
        ]
        decisions = screen_batch(records)
        reason = decisions[0]["reason"]
        assert "ACC-****" in reason
        assert "ACC-1001" not in reason


class TestScreenBatchRestrictedDestination:
    """Test restricted destination screening."""

    def test_restricted_destination_acc9999(self):
        """ACC-9999 is a restricted destination."""
        records = [
            {
                "transaction_id": "TXN003",
                "amount_usd": "9999.99",
                "source_account": "ACC-1003",
                "destination_account": "ACC-9999",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert decisions[0]["status"] == "REJECTED"
        assert "restricted_destination" in decisions[0]["flags"]

    def test_restricted_destination_acc6666(self):
        """ACC-6666 is a restricted destination."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "1000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-6666",
                "risk_score": 5,
                "risk_band": "LOW",
            }
        ]
        decisions = screen_batch(records)
        assert decisions[0]["status"] == "REJECTED"

    def test_restricted_destination_acc0000(self):
        """ACC-0000 is a restricted destination."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "1000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-0000",
                "risk_score": 5,
                "risk_band": "LOW",
            }
        ]
        decisions = screen_batch(records)
        assert decisions[0]["status"] == "REJECTED"

    def test_non_restricted_destination_passes(self):
        """Non-restricted destination does not trigger rejection."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "1000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 5,
                "risk_band": "LOW",
            }
        ]
        decisions = screen_batch(records)
        assert decisions[0]["status"] == "PASSED"
        assert "restricted_destination" not in decisions[0]["flags"]

    def test_restricted_destination_reason_masked(self):
        """Restricted destination reason masks the account."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "1000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-9999",
                "risk_score": 5,
                "risk_band": "LOW",
            }
        ]
        decisions = screen_batch(records)
        reason = decisions[0]["reason"]
        assert "ACC-****" in reason
        assert "ACC-9999" not in reason


class TestScreenBatchMultipleFlagsAndReasons:
    """Test interactions between multiple flags and rejection reasons."""

    def test_ctr_and_structuring_flags_both_present(self):
        """Amount 10000+ with structuring band flag gets both flags."""
        records = [
            {
                "transaction_id": "TEST",
                "amount_usd": "10100.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        # 10100 is >= 10000 but not in [9000, 10000), so only CTR flag
        assert "ctr_reporting_required" in decisions[0]["flags"]
        assert "possible_structuring" not in decisions[0]["flags"]

    def test_restricted_and_structuring_flags_both_applied(self):
        """Restricted destination + structuring flags both recorded."""
        records = [
            {
                "transaction_id": "TXN003",
                "amount_usd": "9999.99",
                "source_account": "ACC-1003",
                "destination_account": "ACC-9999",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        assert "possible_structuring" in decisions[0]["flags"]
        assert "restricted_destination" in decisions[0]["flags"]
        assert decisions[0]["status"] == "REJECTED"

    def test_restricted_destination_wins_reason(self):
        """Restricted destination reason is used when both fires."""
        records = [
            {
                "transaction_id": "TXN003",
                "amount_usd": "9999.99",
                "source_account": "ACC-1003",
                "destination_account": "ACC-9999",
                "risk_score": 40,
                "risk_band": "MEDIUM",
            }
        ]
        decisions = screen_batch(records)
        reason = decisions[0]["reason"]
        assert "restricted-destination list" in reason


class TestScreenBatchRecordOrder:
    """Test that output records match input order."""

    def test_output_order_matches_input(self):
        """Output decisions are in same order as input records."""
        records = [
            {
                "transaction_id": "A",
                "amount_usd": "1000.00",
                "source_account": "ACC-1001",
                "destination_account": "ACC-2001",
                "risk_score": 5,
                "risk_band": "LOW",
            },
            {
                "transaction_id": "B",
                "amount_usd": "2000.00",
                "source_account": "ACC-1002",
                "destination_account": "ACC-2002",
                "risk_score": 5,
                "risk_band": "LOW",
            },
            {
                "transaction_id": "C",
                "amount_usd": "3000.00",
                "source_account": "ACC-1003",
                "destination_account": "ACC-2003",
                "risk_score": 5,
                "risk_band": "LOW",
            },
        ]
        decisions = screen_batch(records)
        assert len(decisions) == 3
        assert decisions[0]["transaction_id"] == "A"
        assert decisions[1]["transaction_id"] == "B"
        assert decisions[2]["transaction_id"] == "C"


class TestRunStage:
    """Test the compliance stage as a whole."""

    def test_run_stage_screens_batch(self, shared_dir: Path, processing_dir: Path):
        """Run stage processes scored records and applies screening."""
        from pipeline.envelope import write_message

        # Create scored records
        txn1 = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "1500.00",
            "currency": "USD",
            "amount_usd": "1500.00",
            "transaction_type": "transfer",
            "risk_score": 5,
            "risk_band": "LOW",
        }
        txn2 = {
            "transaction_id": "TXN002",
            "timestamp": "2026-03-16T09:15:00Z",
            "source_account": "ACC-1002",
            "destination_account": "ACC-3001",
            "amount": "25000.00",
            "currency": "USD",
            "amount_usd": "25000.00",
            "transaction_type": "wire_transfer",
            "risk_score": 40,
            "risk_band": "MEDIUM",
        }

        # Write input envelope (scored.json)
        output_dir = shared_dir / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        write_message(
            output_dir / "scored.json",
            "fraud_detector",
            "compliance",
            "transaction_batch",
            [txn1, txn2],
            processing_dir,
        )

        # Run stage
        run_id = "test-run-001"
        survivors = run_stage(shared_dir, run_id)

        # Both should survive (no rejections)
        assert len(survivors) == 2
        assert survivors[0]["compliance_flags"] == []
        assert "ctr_reporting_required" in survivors[1]["compliance_flags"]
