"""Tests for pipeline.audit — append-only audit trail and PII masking.

Tests the Mid-Level Objective: every stage decision is reconstructable from the
audit trail alone, and account numbers are never unmasked in logs.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline.audit import (
    mask_account,
    record_audit,
    read_audit,
    utc_now_iso,
    parse_iso_utc,
)


class TestMaskAccount:
    """Test account identifier masking."""

    def test_mask_account_with_dash(self):
        """ACC-1001 masks to ACC-****."""
        assert mask_account("ACC-1001") == "ACC-****"

    def test_mask_account_with_underscore(self):
        """ACC_1001 masks to ACC_****."""
        assert mask_account("ACC_1001") == "ACC_****"

    def test_mask_account_with_multiple_separators(self):
        """Last separator is the split point."""
        assert mask_account("ACC-SUB-1001") == "ACC-SUB-****"

    def test_mask_account_with_underscore_and_dash(self):
        """Last separator (rightmost) is used."""
        # Find the rightmost separator
        result = mask_account("ACC-SUB_1001")
        assert result == "ACC-SUB_****"

    def test_mask_account_no_separator(self):
        """Account with no separator masks to ****."""
        assert mask_account("ACC1001") == "****"

    def test_mask_account_empty_string(self):
        """Empty string masks to ****."""
        assert mask_account("") == "****"

    def test_mask_account_none(self):
        """None masks to ****."""
        assert mask_account(None) == "****"

    def test_mask_account_only_separator(self):
        """Just a dash masks to -****."""
        assert mask_account("-") == "-****"

    def test_mask_account_multiple_dashes(self):
        """Account with trailing dash: ACC-SUB- masks with last dash preserved."""
        assert mask_account("ACC-SUB-") == "ACC-SUB-****"

    def test_mask_account_preserves_prefix(self):
        """Masking preserves everything up to and including the last separator."""
        assert mask_account("BANK-ACCOUNT-NUMBER") == "BANK-ACCOUNT-****"


class TestRecordAudit:
    """Test appending audit records."""

    def test_record_audit_passed(self, shared_dir: Path):
        """Record a PASSED outcome."""
        result = record_audit(shared_dir, "validator", "TXN001", "PASSED")
        assert result["stage"] == "validator"
        assert result["transaction_id"] == "TXN001"
        assert result["outcome"] == "PASSED"
        assert result["reason"] is None
        assert "timestamp" in result
        assert "details" in result

    def test_record_audit_rejected_requires_reason(self, shared_dir: Path):
        """REJECTED outcome requires a reason."""
        with pytest.raises(ValueError, match="requires a reason"):
            record_audit(shared_dir, "validator", "TXN001", "REJECTED")

    def test_record_audit_flagged_requires_reason(self, shared_dir: Path):
        """FLAGGED outcome requires a reason."""
        with pytest.raises(ValueError, match="requires a reason"):
            record_audit(shared_dir, "fraud_detector", "TXN001", "FLAGGED")

    def test_record_audit_invalid_outcome(self, shared_dir: Path):
        """Invalid outcome raises ValueError."""
        with pytest.raises(ValueError, match="not one of"):
            record_audit(shared_dir, "validator", "TXN001", "INVALID")

    def test_record_audit_rejected_with_reason(self, shared_dir: Path):
        """REJECTED outcome with reason is accepted."""
        result = record_audit(
            shared_dir,
            "validator",
            "TXN006",
            "REJECTED",
            reason="currency XYZ is not a recognised ISO 4217 code",
        )
        assert result["outcome"] == "REJECTED"
        assert "XYZ" in result["reason"]

    def test_record_audit_with_details(self, shared_dir: Path):
        """Audit record can include details object."""
        details = {"amount_usd": "1500.00", "risk_score": 5}
        result = record_audit(
            shared_dir, "fraud_detector", "TXN001", "PASSED", details=details
        )
        assert result["details"] == details

    def test_record_audit_settled_outcome(self, shared_dir: Path):
        """SETTLED is a valid outcome."""
        result = record_audit(shared_dir, "settlement", "TXN001", "SETTLED")
        assert result["outcome"] == "SETTLED"

    def test_audit_log_appends(self, shared_dir: Path):
        """Multiple audit records append to the same file."""
        record_audit(shared_dir, "validator", "TXN001", "PASSED")
        record_audit(
            shared_dir,
            "fraud_detector",
            "TXN001",
            "FLAGGED",
            reason="risk_band HIGH: score 60",
        )

        # Read the log and verify both records are present
        audit_file = shared_dir / "audit" / "audit-log.jsonl"
        assert audit_file.exists()
        with audit_file.open("r", encoding="utf-8") as f:
            lines = f.readlines()
        assert len(lines) == 2
        first = json.loads(lines[0])
        second = json.loads(lines[1])
        assert first["stage"] == "validator"
        assert second["stage"] == "fraud_detector"

    def test_audit_log_never_truncated(self, shared_dir: Path):
        """Audit log is append-only, never rewritten."""
        record_audit(shared_dir, "validator", "TXN001", "PASSED")
        audit_file = shared_dir / "audit" / "audit-log.jsonl"
        original_size = audit_file.stat().st_size

        # Append another record
        record_audit(shared_dir, "fraud_detector", "TXN001", "PASSED")
        new_size = audit_file.stat().st_size

        # Size must increase, not stay same
        assert new_size > original_size

    def test_audit_creates_directory(self, shared_dir: Path):
        """Audit directory is created if absent."""
        assert not (shared_dir / "audit").exists()
        record_audit(shared_dir, "validator", "TXN001", "PASSED")
        assert (shared_dir / "audit").exists()
        assert (shared_dir / "audit" / "audit-log.jsonl").exists()


class TestReadAudit:
    """Test reading the audit log."""

    def test_read_audit_empty(self, shared_dir: Path):
        """Reading from nonexistent audit log returns empty list."""
        result = read_audit(shared_dir)
        assert result == []

    def test_read_audit_single_record(self, shared_dir: Path):
        """Read back a single audit record."""
        record_audit(shared_dir, "validator", "TXN001", "PASSED")
        records = read_audit(shared_dir)
        assert len(records) == 1
        assert records[0]["transaction_id"] == "TXN001"
        assert records[0]["outcome"] == "PASSED"

    def test_read_audit_multiple_records(self, shared_dir: Path):
        """Read back multiple audit records in order."""
        record_audit(shared_dir, "validator", "TXN001", "PASSED")
        record_audit(
            shared_dir,
            "fraud_detector",
            "TXN001",
            "PASSED",
            details={"risk_score": 5},
        )
        record_audit(shared_dir, "validator", "TXN002", "PASSED")

        records = read_audit(shared_dir)
        assert len(records) == 3
        assert records[0]["transaction_id"] == "TXN001"
        assert records[0]["stage"] == "validator"
        assert records[1]["transaction_id"] == "TXN001"
        assert records[1]["stage"] == "fraud_detector"
        assert records[2]["transaction_id"] == "TXN002"

    def test_read_audit_preserves_details(self, shared_dir: Path):
        """Audit log preserves details object."""
        details = {"amount": "100.00", "fee": "1.00"}
        record_audit(shared_dir, "settlement", "TXN001", "SETTLED", details=details)
        records = read_audit(shared_dir)
        assert len(records) == 1
        assert records[0]["details"] == details

    def test_audit_no_account_numbers_in_details(self, shared_dir: Path):
        """Details should not contain unmasked account numbers (masking is caller's responsibility)."""
        # The audit module doesn't enforce this; it's the caller's responsibility.
        # This test just documents the expectation.
        details = {"source_account_masked": "ACC-****"}
        record_audit(shared_dir, "validator", "TXN001", "PASSED", details=details)
        records = read_audit(shared_dir)
        assert "source_account_masked" in records[0]["details"]
        assert records[0]["details"]["source_account_masked"] == "ACC-****"


class TestTimestamps:
    """Test timestamp generation and parsing."""

    def test_utc_now_iso_format(self):
        """UTC now timestamp is ISO 8601 with Z."""
        ts = utc_now_iso()
        assert isinstance(ts, str)
        assert ts.endswith("Z")
        assert "T" in ts
        # Should parse without error
        parse_iso_utc(ts)

    def test_parse_iso_utc_valid(self):
        """Parse a valid ISO 8601 UTC timestamp."""
        ts = "2026-03-16T10:00:00Z"
        dt = parse_iso_utc(ts)
        assert dt.year == 2026
        assert dt.month == 3
        assert dt.day == 16
        assert dt.hour == 10
        assert dt.minute == 0
        assert dt.second == 0
        assert dt.tzinfo is not None

    def test_parse_iso_utc_timezone_aware(self):
        """Parsed timestamp is timezone-aware UTC."""
        ts = "2026-03-16T10:00:00Z"
        dt = parse_iso_utc(ts)
        # Should be UTC
        assert dt.utcoffset().total_seconds() == 0

    def test_parse_iso_utc_with_microseconds(self):
        """Parse timestamp with microseconds."""
        ts = "2026-03-16T10:00:00.123456Z"
        dt = parse_iso_utc(ts)
        assert dt.year == 2026
        assert dt.microsecond == 123456
