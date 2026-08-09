"""Tests for pipeline.settlement — fee calculation and settlement.

Tests the Mid-Level Objective: settlement arithmetic is exact and reproducible
with Decimal, never float.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from pipeline.settlement import settle_transaction, run_stage
from pipeline.envelope import write_message, read_message


class TestSettleTransactionFees:
    """Test fee calculation by transaction type."""

    def test_transfer_fee_rate_0_10_percent(self):
        """Transfer fee is 0.10% of amount."""
        record = {
            "transaction_id": "TXN001",
            "amount": "1500.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        # 1500 * 0.001 = 1.50
        assert result["status"] == "SETTLED"
        assert result["fee"] == "1.50"

    def test_transfer_fee_minimum(self):
        """Transfer fee is clamped to minimum (0.50)."""
        record = {
            "transaction_id": "TEST",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        # 100 * 0.001 = 0.10, clamped to 0.50
        assert result["fee"] == "0.50"

    def test_transfer_fee_maximum(self):
        """Transfer fee is clamped to maximum (25.00)."""
        record = {
            "transaction_id": "TEST",
            "amount": "100000.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        # 100000 * 0.001 = 100.00, clamped to 25.00
        assert result["fee"] == "25.00"

    def test_wire_transfer_fee_rate_0_25_percent(self):
        """Wire transfer fee is 0.25% of amount."""
        record = {
            "transaction_id": "TXN002",
            "amount": "25000.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",
        }
        result = settle_transaction(record)
        # 25000 * 0.0025 = 62.50
        assert result["fee"] == "62.50"

    def test_wire_transfer_fee_minimum(self):
        """Wire transfer fee minimum is 10.00."""
        record = {
            "transaction_id": "TEST",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",
        }
        result = settle_transaction(record)
        # 100 * 0.0025 = 0.25, clamped to 10.00
        assert result["fee"] == "10.00"

    def test_wire_transfer_fee_maximum(self):
        """Wire transfer fee maximum is 100.00."""
        record = {
            "transaction_id": "TXN005",
            "amount": "75000.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",
        }
        result = settle_transaction(record)
        # 75000 * 0.0025 = 187.50, clamped to 100.00
        assert result["fee"] == "100.00"

    def test_payment_fee_rate_0_15_percent(self):
        """Payment fee is 0.15% of amount."""
        record = {
            "transaction_id": "TEST",
            "amount": "1000.00",
            "currency": "USD",
            "transaction_type": "payment",
        }
        result = settle_transaction(record)
        # 1000 * 0.0015 = 1.50
        assert result["fee"] == "1.50"

    def test_refund_fee_zero(self):
        """Refund has zero fee."""
        record = {
            "transaction_id": "TEST",
            "amount": "1000.00",
            "currency": "USD",
            "transaction_type": "refund",
        }
        result = settle_transaction(record)
        assert result["fee"] == "0.00"


class TestSettleTransactionFeeExceedsAmount:
    """Test rejection when fee exceeds amount."""

    def test_fee_exceeds_amount_rejected(self):
        """Transaction rejected when fee >= amount."""
        record = {
            "transaction_id": "TEST",
            "amount": "5.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",  # min fee 10.00
        }
        result = settle_transaction(record)
        assert result["status"] == "REJECTED"
        assert "exceeds the transaction amount" in result["reason"]

    def test_fee_exactly_equals_amount_rejected(self):
        """Transaction rejected when fee == amount."""
        record = {
            "transaction_id": "TEST",
            "amount": "10.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",  # min fee 10.00
        }
        result = settle_transaction(record)
        assert result["status"] == "REJECTED"

    def test_fee_less_than_amount_settled(self):
        """Transaction settled when fee < amount."""
        record = {
            "transaction_id": "TEST",
            "amount": "100.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",  # min fee 10.00
        }
        result = settle_transaction(record)
        assert result["status"] == "SETTLED"


class TestSettleTransactionForeignCurrency:
    """Test fee calculation in foreign currencies."""

    def test_eur_fee_converted(self):
        """Fee in EUR is converted from USD bounds."""
        record = {
            "transaction_id": "TXN004",
            "amount": "500.00",
            "currency": "EUR",
            "transaction_type": "transfer",  # rate 0.10%, min 0.50 USD
        }
        result = settle_transaction(record)
        # 500 EUR * 0.001 = 0.50 EUR
        # Minimum in EUR: 0.50 USD / 1.08 = 0.4629... rounded to 0.46 EUR
        # So fee is 0.50 EUR (rate gives 0.50, which is above minimum)
        assert result["status"] == "SETTLED"
        assert Decimal(result["fee"]) > Decimal("0")

    def test_jpy_fee_quantized(self):
        """Fee in JPY is quantized to whole units."""
        record = {
            "transaction_id": "TEST",
            "amount": "10000",
            "currency": "JPY",
            "transaction_type": "transfer",  # rate 0.10%, min 0.50 USD
        }
        result = settle_transaction(record)
        # 10000 JPY * 0.001 = 10 JPY (rate gives 10)
        # Minimum in JPY: 0.50 USD / 0.0067 = 74.626... rounded up to 75 JPY
        # So fee is 75 JPY (the minimum)
        # The fee should be an integer
        fee_decimal = Decimal(result["fee"])
        assert fee_decimal % 1 == 0  # No fractional part


class TestSettleTransactionNetAndSettledAmount:
    """Test net amount and settled amount calculation."""

    def test_net_is_amount_minus_fee(self):
        """Net = amount - fee."""
        record = {
            "transaction_id": "TXN001",
            "amount": "1500.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        # Fee is 1.50, net is 1500.00 - 1.50 = 1498.50
        assert result["net"] == "1498.50"

    def test_settled_amount_usd_from_net(self):
        """Settled amount = net * rate, quantized to USD."""
        record = {
            "transaction_id": "TXN001",
            "amount": "1500.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        # Net 1498.50 USD * 1.0 = 1498.50 USD
        assert result["settled_amount"] == "1498.50"

    def test_settled_amount_from_eur(self):
        """Settled amount from EUR: net EUR * rate."""
        record = {
            "transaction_id": "TXN004",
            "amount": "500.00",
            "currency": "EUR",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        # 500 EUR * 0.001 = 0.50 EUR (rate)
        # Net = 500.00 - 0.50 = 499.50 EUR
        # Settled = 499.50 * 1.08 = 539.46 USD
        assert result["settled_amount"] == "539.46"

    def test_settled_amount_quantized_usd(self):
        """Settled amount is quantized to USD (2 decimal places)."""
        record = {
            "transaction_id": "TEST",
            "amount": "333.33",
            "currency": "EUR",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        # The result should have exactly 2 decimal places
        settled = Decimal(result["settled_amount"])
        quantized = settled.quantize(Decimal("0.01"))
        assert settled == quantized


class TestSettleTransactionRate:
    """Test FX rate in settlement."""

    def test_rate_usd_is_1(self):
        """USD rate is 1.000000."""
        record = {
            "transaction_id": "TXN001",
            "amount": "1500.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        assert result["rate"] == "1.000000"

    def test_rate_eur_is_1_08(self):
        """EUR rate is 1.080000."""
        record = {
            "transaction_id": "TXN004",
            "amount": "500.00",
            "currency": "EUR",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        assert result["rate"] == "1.080000"

    def test_rate_jpy_is_0_0067(self):
        """JPY rate is 0.006700."""
        record = {
            "transaction_id": "TEST",
            "amount": "10000",
            "currency": "JPY",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        assert result["rate"] == "0.006700"


class TestSettleTransactionSettlementCurrency:
    """Test that settlement currency is always USD."""

    def test_settlement_currency_always_usd(self):
        """Settlement currency is always USD."""
        for currency in ["USD", "EUR", "JPY", "GBP"]:
            record = {
                "transaction_id": "TEST",
                "amount": "1000.00",
                "currency": currency,
                "transaction_type": "transfer",
            }
            result = settle_transaction(record)
            assert result["settlement_currency"] == "USD"


class TestSettleTransactionSampleData:
    """Test settlement against the specification's sample data."""

    def test_txn001_1500_usd_transfer(self):
        """TXN001: 1500 USD transfer settles to 1498.50."""
        record = {
            "transaction_id": "TXN001",
            "amount": "1500.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        assert result["status"] == "SETTLED"
        assert result["fee"] == "1.50"
        assert result["settled_amount"] == "1498.50"

    def test_txn002_25000_usd_wire(self):
        """TXN002: 25000 USD wire_transfer settles to 24937.50."""
        record = {
            "transaction_id": "TXN002",
            "amount": "25000.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",
        }
        result = settle_transaction(record)
        assert result["status"] == "SETTLED"
        assert result["fee"] == "62.50"
        assert result["settled_amount"] == "24937.50"

    def test_txn004_500_eur_transfer(self):
        """TXN004: 500 EUR transfer settles to 539.46 USD."""
        record = {
            "transaction_id": "TXN004",
            "amount": "500.00",
            "currency": "EUR",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        assert result["status"] == "SETTLED"
        # Fee is min(500 * 0.001, 0.50 max) = min(0.50, 0.50) = 0.50 EUR
        # In USD: 0.50 / 1.08 = 0.4629... rounds to 0.46 USD
        # Actually, wait: minimum is in USD, so we convert USD min to EUR
        # 0.50 USD / 1.08 (rate) = 0.4629... rounds to 0.46 EUR
        # Fee = max(0.50 EUR calc, 0.46 EUR min) = 0.50 EUR
        assert result["settled_amount"] == "539.46"

    def test_txn005_75000_usd_wire(self):
        """TXN005: 75000 USD wire_transfer settles to 74900.00."""
        record = {
            "transaction_id": "TXN005",
            "amount": "75000.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",
        }
        result = settle_transaction(record)
        assert result["status"] == "SETTLED"
        # Fee: 75000 * 0.0025 = 187.50, clamped to 100.00
        assert result["fee"] == "100.00"
        assert result["settled_amount"] == "74900.00"

    def test_txn008_3200_usd_transfer(self):
        """TXN008: 3200 USD transfer settles to 3196.80."""
        record = {
            "transaction_id": "TXN008",
            "amount": "3200.00",
            "currency": "USD",
            "transaction_type": "transfer",
        }
        result = settle_transaction(record)
        assert result["status"] == "SETTLED"
        assert result["fee"] == "3.20"
        assert result["settled_amount"] == "3196.80"


class TestRunStage:
    """Test the settlement stage as a whole."""

    def test_run_stage_settles_records(self, shared_dir: Path, processing_dir: Path):
        """Run stage processes screened records and settles them."""
        from pipeline.envelope import write_message

        # Create screened records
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
            "compliance_flags": [],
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
            "compliance_flags": ["ctr_reporting_required"],
        }

        # Write input envelope (screened.json)
        output_dir = shared_dir / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        write_message(
            output_dir / "screened.json",
            "compliance",
            "settlement",
            "transaction_batch",
            [txn1, txn2],
            processing_dir,
        )

        # Run stage
        run_id = "test-run-001"
        survivors = run_stage(shared_dir, run_id)

        # Both should settle
        assert len(survivors) == 2
        assert survivors[0]["settled_amount"] == "1498.50"
        assert survivors[1]["settled_amount"] == "24937.50"

        # Check that output file was written
        output_file = shared_dir / "output" / "settled.json"
        assert output_file.exists()
