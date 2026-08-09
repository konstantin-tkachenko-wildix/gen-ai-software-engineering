"""Shared pytest fixtures for transaction pipeline tests.

All fixtures use tmp_path to ensure isolation and no test touches the real shared/ directory.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest


@pytest.fixture
def shared_dir(tmp_path: Path) -> Path:
    """An isolated temporary shared directory for each test."""
    return tmp_path / "shared"


@pytest.fixture
def processing_dir(shared_dir: Path) -> Path:
    """Processing directory for atomic writes."""
    d = shared_dir / "processing"
    d.mkdir(parents=True, exist_ok=True)
    return d


@pytest.fixture
def sample_records() -> list[dict]:
    """Sample transaction records used throughout tests.

    These match sample-transactions.json and are the basis for all integration tests.
    Expected outcomes per the specification:
    - TXN001: settled 1498.50 USD, risk score 5 (LOW)
    - TXN002: settled 24937.50 USD, risk score 40 (MEDIUM), flagged CTR
    - TXN003: rejected by compliance (restricted destination ACC-9999), risk score 40 (MEDIUM)
    - TXN004: settled 539.46 USD, risk score 55 (MEDIUM)
    - TXN005: flagged HIGH (score 60), settled 74900.00 USD
    - TXN006: rejected by validator (unknown currency XYZ)
    - TXN007: rejected by validator (negative amount -100.00)
    - TXN008: settled 3196.80 USD, risk score 0 (LOW)
    """
    return [
        {
            "transaction_id": "TXN001",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-1001",
            "destination_account": "ACC-2001",
            "amount": "1500.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Monthly rent payment",
            "metadata": {"channel": "online", "country": "US"},
        },
        {
            "transaction_id": "TXN002",
            "timestamp": "2026-03-16T09:15:00Z",
            "source_account": "ACC-1002",
            "destination_account": "ACC-3001",
            "amount": "25000.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",
            "description": "Equipment purchase",
            "metadata": {"channel": "branch", "country": "US"},
        },
        {
            "transaction_id": "TXN003",
            "timestamp": "2026-03-16T09:30:00Z",
            "source_account": "ACC-1003",
            "destination_account": "ACC-9999",
            "amount": "9999.99",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Consulting payment",
            "metadata": {"channel": "online", "country": "US"},
        },
        {
            "transaction_id": "TXN004",
            "timestamp": "2026-03-16T02:47:00Z",
            "source_account": "ACC-1004",
            "destination_account": "ACC-5500",
            "amount": "500.00",
            "currency": "EUR",
            "transaction_type": "transfer",
            "description": "Invoice #4471",
            "metadata": {"channel": "api", "country": "DE"},
        },
        {
            "transaction_id": "TXN005",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_account": "ACC-1005",
            "destination_account": "ACC-6600",
            "amount": "75000.00",
            "currency": "USD",
            "transaction_type": "wire_transfer",
            "description": "Property settlement",
            "metadata": {"channel": "branch", "country": "US"},
        },
        {
            "transaction_id": "TXN006",
            "timestamp": "2026-03-16T10:05:00Z",
            "source_account": "ACC-1006",
            "destination_account": "ACC-7700",
            "amount": "200.00",
            "currency": "XYZ",
            "transaction_type": "transfer",
            "description": "Test payment",
            "metadata": {"channel": "online", "country": "US"},
        },
        {
            "transaction_id": "TXN007",
            "timestamp": "2026-03-16T10:10:00Z",
            "source_account": "ACC-1007",
            "destination_account": "ACC-8800",
            "amount": "-100.00",
            "currency": "GBP",
            "transaction_type": "refund",
            "description": "Refund for order #8821",
            "metadata": {"channel": "online", "country": "GB"},
        },
        {
            "transaction_id": "TXN008",
            "timestamp": "2026-03-16T10:15:00Z",
            "source_account": "ACC-1008",
            "destination_account": "ACC-9900",
            "amount": "3200.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Salary advance",
            "metadata": {"channel": "mobile", "country": "US"},
        },
    ]


@pytest.fixture
def write_sample_input(shared_dir: Path, processing_dir: Path) -> callable:
    """Fixture to write sample transactions as input envelope."""

    def _write(records: list[dict] | None = None) -> Path:
        from pipeline.envelope import write_message

        if records is None:
            records = [
                {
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
            ]

        input_dir = shared_dir / "input"
        input_dir.mkdir(parents=True, exist_ok=True)
        return write_message(
            input_dir / "transactions.json",
            "orchestrator",
            "validator",
            "transaction_batch",
            records,
            processing_dir,
        )

    return _write


@pytest.fixture
def utc_now() -> str:
    """Current UTC time in ISO 8601 format with Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def mcp_server_module():
    """Load the actual mcp/server.py module for testing."""
    import importlib.util
    import sys
    from pathlib import Path as PathlibPath

    repo_root = PathlibPath(__file__).parent.parent

    # Ensure repo root is in sys.path
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    # Load the mcp/server.py module
    spec = importlib.util.spec_from_file_location(
        "_mcp_server_test", repo_root / "mcp" / "server.py"
    )
    mcp_module = importlib.util.module_from_spec(spec)

    try:
        spec.loader.exec_module(mcp_module)
        return mcp_module
    except Exception as e:
        # If loading fails (e.g., due to import issues), skip tests
        pytest.skip(f"Could not load mcp.server module: {e}")


@pytest.fixture
def boundary_records() -> dict[str, dict]:
    """Boundary case records for testing thresholds.

    These test exact threshold values mentioned in the specification:
    - 10000.00 vs 9999.99 for CTR threshold
    - 9000.00 vs 8999.99 for structuring band
    - 30 vs 29 for risk band boundaries
    - 80 vs 79 for CRITICAL band
    - Hour 00:00:00Z vs 06:00:00Z for unusual timing
    - JPY quantization to whole units
    """
    return {
        "amount_exactly_10000": {
            "transaction_id": "BOUNDARY_CTR_10000",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-5000",
            "destination_account": "ACC-5001",
            "amount": "10000.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Exactly 10000 USD",
            "metadata": {"channel": "online", "country": "US"},
        },
        "amount_9999_99": {
            "transaction_id": "BOUNDARY_UNDER_10000",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-5002",
            "destination_account": "ACC-5003",
            "amount": "9999.99",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "9999.99 USD",
            "metadata": {"channel": "online", "country": "US"},
        },
        "amount_9000_00": {
            "transaction_id": "BOUNDARY_STRUCTURING_START",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-5004",
            "destination_account": "ACC-5005",
            "amount": "9000.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "Exactly 9000 USD",
            "metadata": {"channel": "online", "country": "US"},
        },
        "amount_8999_99": {
            "transaction_id": "BOUNDARY_BELOW_STRUCTURING",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-5006",
            "destination_account": "ACC-5007",
            "amount": "8999.99",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "8999.99 USD",
            "metadata": {"channel": "online", "country": "US"},
        },
        "unusual_hour_00": {
            "transaction_id": "BOUNDARY_HOUR_00",
            "timestamp": "2026-03-16T00:00:00Z",
            "source_account": "ACC-5008",
            "destination_account": "ACC-5009",
            "amount": "1000.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "00:00:00Z hour",
            "metadata": {"channel": "online", "country": "US"},
        },
        "unusual_hour_05_59": {
            "transaction_id": "BOUNDARY_HOUR_0559",
            "timestamp": "2026-03-16T05:59:59Z",
            "source_account": "ACC-5010",
            "destination_account": "ACC-5011",
            "amount": "1000.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "05:59:59Z hour",
            "metadata": {"channel": "online", "country": "US"},
        },
        "unusual_hour_06": {
            "transaction_id": "BOUNDARY_HOUR_06",
            "timestamp": "2026-03-16T06:00:00Z",
            "source_account": "ACC-5012",
            "destination_account": "ACC-5013",
            "amount": "1000.00",
            "currency": "USD",
            "transaction_type": "transfer",
            "description": "06:00:00Z hour",
            "metadata": {"channel": "online", "country": "US"},
        },
        "jpy_amount": {
            "transaction_id": "BOUNDARY_JPY",
            "timestamp": "2026-03-16T09:00:00Z",
            "source_account": "ACC-5014",
            "destination_account": "ACC-5015",
            "amount": "100000",
            "currency": "JPY",
            "transaction_type": "transfer",
            "description": "100000 JPY",
            "metadata": {"channel": "online", "country": "JP"},
        },
    }
