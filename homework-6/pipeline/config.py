"""Single source of reference data for the pipeline.

Every monetary value and rate here is a :class:`decimal.Decimal` built from a
string.  No ``float`` appears in this module, or anywhere else in the tree.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


class UnknownCurrencyError(KeyError):
    """Raised for a currency code that is not on the ISO 4217 allow-list."""


@dataclass(frozen=True)
class CurrencySpec:
    """An allowed settlement/transaction currency."""

    code: str
    minor_unit: int
    rate_to_usd: Decimal


@dataclass(frozen=True)
class FeeSpec:
    """Fee policy for one transaction type.

    ``minimum`` and ``maximum`` are USD-denominated and are converted into the
    transaction's own currency before being applied.
    """

    rate: Decimal
    minimum: Decimal
    maximum: Decimal


CURRENCIES: dict[str, CurrencySpec] = {
    "USD": CurrencySpec("USD", 2, Decimal("1.000000")),
    "EUR": CurrencySpec("EUR", 2, Decimal("1.080000")),
    "GBP": CurrencySpec("GBP", 2, Decimal("1.270000")),
    "CHF": CurrencySpec("CHF", 2, Decimal("1.100000")),
    "CAD": CurrencySpec("CAD", 2, Decimal("0.730000")),
    "AUD": CurrencySpec("AUD", 2, Decimal("0.660000")),
    "JPY": CurrencySpec("JPY", 0, Decimal("0.006700")),
}

SETTLEMENT_CURRENCY = "USD"
DOMESTIC_COUNTRY = "US"

RESTRICTED_DESTINATIONS = frozenset({"ACC-9999", "ACC-6666", "ACC-0000"})

TRANSACTION_TYPES = frozenset({"transfer", "wire_transfer", "refund", "payment"})
CHANNELS = frozenset({"online", "branch", "api", "mobile"})

FEE_SCHEDULE: dict[str, FeeSpec] = {
    "transfer": FeeSpec(Decimal("0.0010"), Decimal("0.50"), Decimal("25.00")),
    "wire_transfer": FeeSpec(Decimal("0.0025"), Decimal("10.00"), Decimal("100.00")),
    "payment": FeeSpec(Decimal("0.0015"), Decimal("0.50"), Decimal("25.00")),
    "refund": FeeSpec(Decimal("0.0000"), Decimal("0.00"), Decimal("0.00")),
}

RISK_POINTS: dict[str, int] = {
    "high_value_tier_3": 60,
    "high_value_tier_2": 40,
    "high_value_tier_1": 20,
    "near_threshold": 15,
    "unusual_timing": 25,
    "cross_border": 20,
    "channel_api": 10,
    "channel_online": 5,
}

RISK_BANDS: dict[str, tuple[int, int]] = {
    "LOW": (0, 29),
    "MEDIUM": (30, 59),
    "HIGH": (60, 79),
    "CRITICAL": (80, 100),
}

CTR_THRESHOLD_USD = Decimal("10000.00")
STRUCTURING_BAND_USD = (Decimal("9000.00"), Decimal("10000.00"))

HIGH_VALUE_TIER_3_USD = Decimal("50000")
HIGH_VALUE_TIER_2_USD = Decimal("10000")
HIGH_VALUE_TIER_1_USD = Decimal("5000")

UNUSUAL_HOUR_START = 0
UNUSUAL_HOUR_END = 6

REQUIRED_FIELDS: tuple[str, ...] = (
    "transaction_id",
    "timestamp",
    "source_account",
    "destination_account",
    "amount",
    "currency",
    "transaction_type",
    "description",
    "metadata.channel",
    "metadata.country",
)


def currency_spec(currency: str) -> CurrencySpec:
    """Return the :class:`CurrencySpec` for ``currency``.

    Lookup is exact: a lowercase or four-letter code is *not* normalised, it
    raises.  The caller decides that a well-formed but unknown code is a
    rejection.
    """
    try:
        return CURRENCIES[currency]
    except (KeyError, TypeError) as exc:
        raise UnknownCurrencyError(
            f"currency {currency!r} is not on the ISO 4217 allow-list"
        ) from exc


def minor_unit_exponent(currency: str) -> Decimal:
    """Return the quantization exponent for ``currency`` (JPY -> ``Decimal(1)``)."""
    return Decimal(1).scaleb(-currency_spec(currency).minor_unit)


def quantize_amount(value: Decimal, currency: str) -> Decimal:
    """Quantize ``value`` to ``currency``'s minor unit with ``ROUND_HALF_UP``."""
    return value.quantize(minor_unit_exponent(currency), rounding=ROUND_HALF_UP)


def to_usd(value: Decimal, currency: str) -> Decimal:
    """Convert ``value`` from ``currency`` into USD at the fixed table rate."""
    return quantize_amount(
        value * currency_spec(currency).rate_to_usd, SETTLEMENT_CURRENCY
    )


def rate_to_usd(currency: str) -> Decimal:
    """Return the fixed USD conversion rate for ``currency``."""
    return currency_spec(currency).rate_to_usd


def band_for_score(score: int) -> str:
    """Return the risk band whose inclusive range contains ``score``."""
    for band, (low, high) in RISK_BANDS.items():
        if low <= score <= high:
            return band
    raise ValueError(f"score {score} is outside 0..100")
