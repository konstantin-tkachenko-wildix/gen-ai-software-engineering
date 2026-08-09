"""Tests for pipeline.validator — the validation stage.

Tests the Mid-Level Objective: every input record reaches exactly one terminal
result file with a specific rejection reason or a PASSED status.

Tests all 10 validation rules from the specification in order.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from pipeline.validator import validate_transaction, run_stage
from pipeline.envelope import write_message, read_message


class TestValidateTransactionRule1:
    """Rule 1: required fields (transaction_id, timestamp, source_account, etc.)"""

    def test_rule1_missing_transaction_id(self):
        """Missing transaction_id is rejected."""
        record = {
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "missing_required_field: transaction_id" in result["reason"]

    def test_rule1_null_transaction_id(self):
        """Null transaction_id is rejected."""
        record = {
            "transaction_id": None,
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "transaction_id" in result["reason"]

    def test_rule1_empty_transaction_id(self):
        """Empty transaction_id is rejected."""
        record = {
            "transaction_id": "",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"

    def test_rule1_missing_source_account(self):
        """Missing source_account is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "source_account" in result["reason"]

    def test_rule1_missing_metadata_channel(self):
        """Missing metadata.channel is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "metadata.channel" in result["reason"]

    def test_rule1_all_fields_present_passes(self):
        """All required fields present passes rule 1."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        # May be rejected by later rules, but not rule 1
        assert result["reason"] is None or "missing_required_field" not in result["reason"]


class TestValidateTransactionRule2:
    """Rule 2: amount must be a valid decimal number."""

    def test_rule2_valid_decimal(self):
        """Valid decimal amount passes rule 2."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not a valid decimal" not in result["reason"]

    def test_rule2_integer_amount(self):
        """Integer amount (no decimal places) is valid."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not a valid decimal" not in result["reason"]

    def test_rule2_invalid_format(self):
        """Amount with comma is not valid decimal."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "1,000.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a valid decimal" in result["reason"]

    def test_rule2_empty_amount(self):
        """Empty amount string is invalid."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"

    def test_rule2_non_numeric(self):
        """Non-numeric amount is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "abc",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a valid decimal" in result["reason"]


class TestValidateTransactionRule3:
    """Rule 3: amount must be greater than zero."""

    def test_rule3_positive_amount_passes(self):
        """Positive amount passes rule 3."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "must be greater than zero" not in result["reason"]

    def test_rule3_negative_amount_rejected(self):
        """Negative amount is rejected (TXN007 case)."""
        record = {
            "transaction_id": "TXN007",
            "timestamp": "2026-03-16T10:10:00Z",
            "source_account": "ACC-1007",
            "destination_account": "ACC-8800",
            "amount": "-100.00",
            "currency": "GBP",
            "transaction_type": "refund",
            "description": "Refund for order",
            "metadata": {"channel": "online", "country": "GB"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "must be greater than zero" in result["reason"]

    def test_rule3_zero_amount_rejected(self):
        """Zero amount is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "0.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "must be greater than zero" in result["reason"]


class TestValidateTransactionRule4:
    """Rule 4: amount decimal places must match currency's minor unit."""

    def test_rule4_usd_two_places_valid(self):
        """USD amount with 2 decimal places is valid."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "more decimal places" not in result["reason"]

    def test_rule4_usd_zero_places_valid(self):
        """USD amount with 0 decimal places is also valid."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "more decimal places" not in result["reason"]

    def test_rule4_usd_three_places_invalid(self):
        """USD amount with 3 decimal places is invalid."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.000",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "more decimal places" in result["reason"]

    def test_rule4_jpy_zero_places_valid(self):
        """JPY amount with 0 decimal places is valid."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "10000",
            "currency": "JPY",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "JP"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "more decimal places" not in result["reason"]

    def test_rule4_jpy_one_place_invalid(self):
        """JPY amount with 1 decimal place is invalid."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "10000.5",
            "currency": "JPY",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "JP"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "more decimal places" in result["reason"]


class TestValidateTransactionRule5:
    """Rule 5: currency must be well-formed (3 uppercase letters)."""

    def test_rule5_valid_currency(self):
        """Valid 3-letter currency code passes."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not a well-formed" not in result["reason"]

    def test_rule5_lowercase_invalid(self):
        """Lowercase currency is not well-formed."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "usd",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a well-formed" in result["reason"]

    def test_rule5_four_letters_invalid(self):
        """Four-letter code is not well-formed."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USDA",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a well-formed" in result["reason"]

    def test_rule5_two_letters_invalid(self):
        """Two-letter code is not well-formed."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "US",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a well-formed" in result["reason"]


class TestValidateTransactionRule6:
    """Rule 6: currency must be on the recognized ISO 4217 allow-list."""

    def test_rule6_recognized_currency(self):
        """Currency on allow-list passes."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "EUR",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not a recognised" not in result["reason"]

    def test_rule6_unknown_currency_rejected(self):
        """Unknown currency (TXN006 case) is rejected."""
        record = {
            "transaction_id": "TXN006",
            "timestamp": "2026-03-16T10:05:00Z",
            "source_account": "ACC-1006",
            "destination_account": "ACC-7700",
            "amount": "200.00",
            "currency": "XYZ",
            "transaction_type": "transfer",
            "description": "Test payment",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a recognised ISO 4217 code" in result["reason"]


class TestValidateTransactionRule7:
    """Rule 7: timestamp must be ISO 8601 UTC ending in Z."""

    def test_rule7_valid_utc_timestamp(self):
        """Valid UTC timestamp passes."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not an ISO 8601" not in result["reason"]

    def test_rule7_missing_z_rejected(self):
        """Timestamp without Z is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00+00:00",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not an ISO 8601 UTC timestamp" in result["reason"]

    def test_rule7_invalid_date_rejected(self):
        """Invalid date is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-13-32T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"


class TestValidateTransactionRule8:
    """Rule 8: transaction_type must be recognized."""

    def test_rule8_valid_type_transfer(self):
        """transfer type is recognized."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not a recognised transaction type" not in result["reason"]

    def test_rule8_invalid_type_rejected(self):
        """Unknown transaction type is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "invalid_type",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a recognised transaction type" in result["reason"]


class TestValidateTransactionRule9:
    """Rule 9: metadata.channel must be recognized."""

    def test_rule9_valid_channel_online(self):
        """online channel is recognized."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not a recognised channel" not in result["reason"]

    def test_rule9_invalid_channel_rejected(self):
        """Unknown channel is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "invalid_channel", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a recognised channel" in result["reason"]


class TestValidateTransactionRule10:
    """Rule 10: metadata.country must be a two-letter ISO 3166-1 alpha-2 code."""

    def test_rule10_valid_country(self):
        """Valid two-letter country code passes."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["reason"] is None or "not a two-letter ISO" not in result["reason"]

    def test_rule10_three_letter_country_rejected(self):
        """Three-letter country code is rejected."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "USA"},
        }
        result = validate_transaction(record)
        assert result["status"] == "REJECTED"
        assert "not a two-letter ISO 3166-1 alpha-2 code" in result["reason"]


class TestValidateTransactionValidResult:
    """Test a transaction that passes all validation rules."""

    def test_valid_transaction_adds_amount_usd(self):
        """A valid transaction has amount_usd computed and added."""
        record = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "1500.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Monthly rent payment",
            "metadata": {"channel": "online", "country": "US"},
        }
        result = validate_transaction(record)
        assert result["status"] == "PASSED"
        assert result["reason"] is None
        assert "amount_usd" in result["record"]
        assert result["record"]["amount_usd"] == "1500.00"


class TestRunStage:
    """Test the validator stage as a whole."""

    def test_run_stage_rejects_and_passes(self, shared_dir: Path, processing_dir: Path):
        """Run stage processes mixed valid and invalid records."""
        # Valid record
        txn1 = {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }
        # Invalid currency
        txn2 = {
            "transaction_id": "TXN006",
            "timestamp": "2026-03-16T10:05:00Z",
            "source_account": "ACC-1006",
            "destination_account": "ACC-7700",
            "amount": "200.00",
            "currency": "XYZ",
            "transaction_type": "transfer",
            "description": "Test",
            "metadata": {"channel": "online", "country": "US"},
        }

        # Write input envelope
        input_dir = shared_dir / "input"
        input_dir.mkdir(parents=True, exist_ok=True)
        write_message(
            input_dir / "transactions.json",
            "orchestrator",
            "validator",
            "transaction_batch",
            [txn1, txn2],
            processing_dir,
        )

        # Run stage
        run_id = "test-run-001"
        survivors = run_stage(shared_dir, run_id)

        # TXN001 passes, TXN006 rejected
        assert len(survivors) == 1
        assert survivors[0]["transaction_id"] == "TXN001"
        assert "amount_usd" in survivors[0]

        # Check that output file was written
        output_file = shared_dir / "output" / "validated.json"
        assert output_file.exists()
        envelope = read_message(output_file)
        assert len(envelope["data"]) == 1

        # Check that result file was written for rejected
        result_file = shared_dir / "results" / "TXN006.json"
        assert result_file.exists()
