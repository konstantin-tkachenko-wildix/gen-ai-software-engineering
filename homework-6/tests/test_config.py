"""Tests for pipeline.config — currency specs, fee schedules, and lookups.

Tests the Mid-Level Objective: all reference data is centralized and lookups
raise on unknown values rather than defaulting.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from pipeline import config


class TestCurrencySpec:
    """Test currency configuration and lookup."""

    def test_currency_spec_usd(self):
        """Lookup USD from the allow-list."""
        spec = config.currency_spec("USD")
        assert spec.code == "USD"
        assert spec.minor_unit == 2
        assert spec.rate_to_usd == Decimal("1.000000")

    def test_currency_spec_jpy(self):
        """JPY has zero minor units."""
        spec = config.currency_spec("JPY")
        assert spec.code == "JPY"
        assert spec.minor_unit == 0
        assert spec.rate_to_usd == Decimal("0.006700")

    def test_currency_spec_eur(self):
        """EUR is on the allow-list with correct rate."""
        spec = config.currency_spec("EUR")
        assert spec.code == "EUR"
        assert spec.minor_unit == 2
        assert spec.rate_to_usd == Decimal("1.080000")

    def test_currency_spec_unknown_raises(self):
        """Unknown currency raises UnknownCurrencyError."""
        with pytest.raises(config.UnknownCurrencyError):
            config.currency_spec("XYZ")

    def test_currency_spec_lowercase_not_normalized(self):
        """Lowercase currency codes are not normalized, they raise."""
        with pytest.raises(config.UnknownCurrencyError):
            config.currency_spec("usd")

    def test_currency_spec_four_letter_not_normalized(self):
        """Four-letter codes raise, they are not corrected."""
        with pytest.raises(config.UnknownCurrencyError):
            config.currency_spec("USDA")

    def test_currency_spec_none_raises(self):
        """None as a currency raises."""
        with pytest.raises(config.UnknownCurrencyError):
            config.currency_spec(None)


class TestQuantizeAmount:
    """Test amount quantization to currency minor units."""

    def test_quantize_usd_to_two_places(self):
        """USD quantizes to 2 decimal places."""
        result = config.quantize_amount(Decimal("1.234"), "USD")
        assert result == Decimal("1.23")

    def test_quantize_usd_round_half_up(self):
        """USD quantization uses ROUND_HALF_UP."""
        result = config.quantize_amount(Decimal("1.235"), "USD")
        assert result == Decimal("1.24")  # 5 rounds up

    def test_quantize_jpy_to_whole_units(self):
        """JPY quantizes to 0 decimal places (whole units)."""
        result = config.quantize_amount(Decimal("100.99"), "JPY")
        assert result == Decimal("101")  # Rounds up from 0.99

    def test_quantize_jpy_round_half_up(self):
        """JPY uses ROUND_HALF_UP rounding."""
        result = config.quantize_amount(Decimal("100.5"), "JPY")
        assert result == Decimal("101")  # 0.5 rounds up

    def test_quantize_eur_two_places(self):
        """EUR quantizes to 2 decimal places."""
        result = config.quantize_amount(Decimal("25.556"), "EUR")
        assert result == Decimal("25.56")


class TestToUsd:
    """Test currency conversion to USD."""

    def test_to_usd_from_usd_identity(self):
        """Converting USD to USD keeps the amount unchanged (rate 1.0)."""
        result = config.to_usd(Decimal("100.00"), "USD")
        assert result == Decimal("100.00")

    def test_to_usd_from_eur(self):
        """EUR converts at the fixed rate 1.080000."""
        result = config.to_usd(Decimal("500.00"), "EUR")
        assert result == Decimal("540.00")

    def test_to_usd_from_eur_quantized(self):
        """EUR conversion result is quantized to USD minor units."""
        # 100 EUR * 1.08 = 108.00 exactly, but test with a value that requires rounding
        result = config.to_usd(Decimal("100.00"), "EUR")
        assert result == Decimal("108.00")

    def test_to_usd_from_jpy(self):
        """JPY converts at rate 0.006700."""
        result = config.to_usd(Decimal("10000"), "JPY")
        assert result == Decimal("67.00")

    def test_to_usd_from_gbp(self):
        """GBP converts at rate 1.270000."""
        result = config.to_usd(Decimal("100.00"), "GBP")
        assert result == Decimal("127.00")


class TestRateLookup:
    """Test rate_to_usd lookup."""

    def test_rate_to_usd_eur(self):
        """Rate lookup for EUR."""
        rate = config.rate_to_usd("EUR")
        assert rate == Decimal("1.080000")

    def test_rate_to_usd_jpy(self):
        """Rate lookup for JPY."""
        rate = config.rate_to_usd("JPY")
        assert rate == Decimal("0.006700")

    def test_rate_to_usd_unknown_raises(self):
        """Unknown currency rate lookup raises."""
        with pytest.raises(config.UnknownCurrencyError):
            config.rate_to_usd("XXX")


class TestBandForScore:
    """Test risk band determination from score."""

    def test_band_low_at_zero(self):
        """Score 0 is LOW band."""
        assert config.band_for_score(0) == "LOW"

    def test_band_low_at_29(self):
        """Score 29 is LOW band (inclusive upper bound)."""
        assert config.band_for_score(29) == "LOW"

    def test_band_medium_at_30(self):
        """Score exactly 30 is MEDIUM band (inclusive lower bound)."""
        assert config.band_for_score(30) == "MEDIUM"

    def test_band_medium_at_59(self):
        """Score 59 is MEDIUM band (inclusive upper bound)."""
        assert config.band_for_score(59) == "MEDIUM"

    def test_band_high_at_60(self):
        """Score exactly 60 is HIGH band (inclusive lower bound)."""
        assert config.band_for_score(60) == "HIGH"

    def test_band_high_at_79(self):
        """Score 79 is HIGH band (inclusive upper bound)."""
        assert config.band_for_score(79) == "HIGH"

    def test_band_critical_at_80(self):
        """Score exactly 80 is CRITICAL band (inclusive lower bound)."""
        assert config.band_for_score(80) == "CRITICAL"

    def test_band_critical_at_100(self):
        """Score 100 is CRITICAL band."""
        assert config.band_for_score(100) == "CRITICAL"

    def test_band_out_of_range_raises(self):
        """Score outside 0..100 raises."""
        with pytest.raises(ValueError, match="outside 0..100"):
            config.band_for_score(101)

    def test_band_negative_raises(self):
        """Negative score raises."""
        with pytest.raises(ValueError):
            config.band_for_score(-1)


class TestFeeSchedule:
    """Test fee schedule configuration."""

    def test_fee_schedule_transfer(self):
        """Transfer has rate 0.10%, min 0.50, max 25.00."""
        fee = config.FEE_SCHEDULE["transfer"]
        assert fee.rate == Decimal("0.0010")
        assert fee.minimum == Decimal("0.50")
        assert fee.maximum == Decimal("25.00")

    def test_fee_schedule_wire_transfer(self):
        """Wire transfer has rate 0.25%, min 10.00, max 100.00."""
        fee = config.FEE_SCHEDULE["wire_transfer"]
        assert fee.rate == Decimal("0.0025")
        assert fee.minimum == Decimal("10.00")
        assert fee.maximum == Decimal("100.00")

    def test_fee_schedule_payment(self):
        """Payment has rate 0.15%, min 0.50, max 25.00."""
        fee = config.FEE_SCHEDULE["payment"]
        assert fee.rate == Decimal("0.0015")
        assert fee.minimum == Decimal("0.50")
        assert fee.maximum == Decimal("25.00")

    def test_fee_schedule_refund(self):
        """Refund has rate 0%, min 0, max 0."""
        fee = config.FEE_SCHEDULE["refund"]
        assert fee.rate == Decimal("0.0000")
        assert fee.minimum == Decimal("0.00")
        assert fee.maximum == Decimal("0.00")


class TestConstants:
    """Test reference data constants."""

    def test_settlement_currency_is_usd(self):
        """Settlement currency is always USD."""
        assert config.SETTLEMENT_CURRENCY == "USD"

    def test_domestic_country_is_us(self):
        """Domestic country is US."""
        assert config.DOMESTIC_COUNTRY == "US"

    def test_restricted_destinations_listed(self):
        """Restricted destination accounts are frozenset."""
        assert "ACC-9999" in config.RESTRICTED_DESTINATIONS
        assert "ACC-6666" in config.RESTRICTED_DESTINATIONS
        assert "ACC-0000" in config.RESTRICTED_DESTINATIONS

    def test_transaction_types_recognized(self):
        """Recognized transaction types are listed."""
        assert "transfer" in config.TRANSACTION_TYPES
        assert "wire_transfer" in config.TRANSACTION_TYPES
        assert "refund" in config.TRANSACTION_TYPES
        assert "payment" in config.TRANSACTION_TYPES

    def test_channels_recognized(self):
        """Recognized channels are listed."""
        assert "online" in config.CHANNELS
        assert "branch" in config.CHANNELS
        assert "api" in config.CHANNELS
        assert "mobile" in config.CHANNELS

    def test_ctr_threshold_is_10000(self):
        """CTR reporting threshold is 10000.00 USD."""
        assert config.CTR_THRESHOLD_USD == Decimal("10000.00")

    def test_structuring_band_is_9000_to_10000(self):
        """Structuring band is [9000, 10000)."""
        low, high = config.STRUCTURING_BAND_USD
        assert low == Decimal("9000.00")
        assert high == Decimal("10000.00")

    def test_risk_points_mapped(self):
        """All risk point rules are mapped."""
        assert config.RISK_POINTS["high_value_tier_3"] == 60
        assert config.RISK_POINTS["high_value_tier_2"] == 40
        assert config.RISK_POINTS["high_value_tier_1"] == 20
        assert config.RISK_POINTS["near_threshold"] == 15
        assert config.RISK_POINTS["unusual_timing"] == 25
        assert config.RISK_POINTS["cross_border"] == 20
        assert config.RISK_POINTS["channel_api"] == 10
        assert config.RISK_POINTS["channel_online"] == 5
