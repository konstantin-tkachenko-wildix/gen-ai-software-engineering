"""Tests for pipeline.reporting — aggregation and run summary.

Tests the Mid-Level Objective: every input record reaches exactly one terminal
result file, and the run summary aggregates them correctly.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from pipeline.reporting import build_summary, run_stage, read_results
from pipeline.envelope import write_json_atomic, read_json


class TestBuildSummary:
    """Test building run summary from results."""

    def test_summary_basic_structure(self, shared_dir: Path, processing_dir: Path):
        """Summary has all required fields."""
        results = [
            {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "1500.00",
                "amount_usd": "1500.00",
                "settled_amount": "1498.50",
                "currency": "USD",
                "risk_score": 5,
                "risk_band": "LOW",
                "compliance_flags": [],
            }
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            1,
            results,
        )

        assert summary["run_id"] == "run-001"
        assert summary["started_at"] == "2026-03-16T10:00:00Z"
        assert summary["finished_at"] == "2026-03-16T10:00:01Z"
        assert "duration_seconds" in summary
        assert summary["input_count"] == 1
        assert "counts_by_status" in summary
        assert "counts_by_terminal_stage" in summary
        assert "counts_by_risk_band" in summary
        assert "totals_by_currency" in summary
        assert "settled_total_usd" in summary
        assert "rejections" in summary
        assert "compliance_flagged" in summary

    def test_summary_counts_by_status(self, shared_dir: Path, processing_dir: Path):
        """Summary counts SETTLED and REJECTED transactions."""
        results = [
            {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "1500.00",
                "amount_usd": "1500.00",
                "settled_amount": "1498.50",
                "currency": "USD",
                "risk_score": 5,
                "risk_band": "LOW",
                "compliance_flags": [],
            },
            {
                "transaction_id": "TXN006",
                "status": "REJECTED",
                "terminal_stage": "validator",
                "reason": "currency XYZ is not a recognised ISO 4217 code",
                "amount": "200.00",
                "currency": "XYZ",
                "risk_score": None,
                "risk_band": None,
                "compliance_flags": None,
            },
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            2,
            results,
        )

        assert summary["counts_by_status"]["SETTLED"] == 1
        assert summary["counts_by_status"]["REJECTED"] == 1

    def test_summary_counts_by_terminal_stage(self, shared_dir: Path, processing_dir: Path):
        """Summary counts rejections by the stage that rejected them."""
        results = [
            {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "1500.00",
                "amount_usd": "1500.00",
                "settled_amount": "1498.50",
                "currency": "USD",
                "risk_score": 5,
                "risk_band": "LOW",
                "compliance_flags": [],
            },
            {
                "transaction_id": "TXN006",
                "status": "REJECTED",
                "terminal_stage": "validator",
                "reason": "currency XYZ is not a recognised ISO 4217 code",
                "amount": "200.00",
                "currency": "XYZ",
                "risk_score": None,
                "risk_band": None,
                "compliance_flags": None,
            },
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            2,
            results,
        )

        assert summary["counts_by_terminal_stage"]["settlement"] == 1
        assert summary["counts_by_terminal_stage"]["validator"] == 1

    def test_summary_risk_bands_exclude_rejections_before_fraud(self, shared_dir: Path, processing_dir: Path):
        """Risk band counts exclude transactions rejected before fraud_detector."""
        results = [
            {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "1500.00",
                "amount_usd": "1500.00",
                "settled_amount": "1498.50",
                "currency": "USD",
                "risk_score": 5,
                "risk_band": "LOW",
                "compliance_flags": [],
            },
            {
                "transaction_id": "TXN006",
                "status": "REJECTED",
                "terminal_stage": "validator",
                "reason": "currency XYZ is not a recognised ISO 4217 code",
                "amount": "200.00",
                "currency": "XYZ",
                "risk_score": None,
                "risk_band": None,
                "compliance_flags": None,
            },
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            2,
            results,
        )

        # Only TXN001 has a risk_band, TXN006 was rejected before scoring
        assert summary["counts_by_risk_band"]["LOW"] == 1
        # Other bands should be 0
        assert summary["counts_by_risk_band"]["MEDIUM"] == 0

    def test_summary_rejections_list(self, shared_dir: Path, processing_dir: Path):
        """Summary includes rejections with reasons."""
        results = [
            {
                "transaction_id": "TXN006",
                "status": "REJECTED",
                "terminal_stage": "validator",
                "reason": "currency XYZ is not a recognised ISO 4217 code",
                "amount": "200.00",
                "currency": "XYZ",
                "risk_score": None,
                "risk_band": None,
                "compliance_flags": None,
            },
            {
                "transaction_id": "TXN007",
                "status": "REJECTED",
                "terminal_stage": "validator",
                "reason": "amount -100.00 must be greater than zero",
                "amount": "-100.00",
                "currency": "GBP",
                "risk_score": None,
                "risk_band": None,
                "compliance_flags": None,
            },
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            2,
            results,
        )

        rejections = summary["rejections"]
        assert len(rejections) == 2
        # Sorted by transaction_id
        assert rejections[0]["transaction_id"] == "TXN006"
        assert "XYZ" in rejections[0]["reason"]
        assert rejections[1]["transaction_id"] == "TXN007"

    def test_summary_compliance_flagged(self, shared_dir: Path, processing_dir: Path):
        """Summary lists transactions with compliance flags."""
        results = [
            {
                "transaction_id": "TXN002",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "25000.00",
                "amount_usd": "25000.00",
                "settled_amount": "24937.50",
                "currency": "USD",
                "risk_score": 40,
                "risk_band": "MEDIUM",
                "compliance_flags": ["ctr_reporting_required"],
            },
            {
                "transaction_id": "TXN005",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "75000.00",
                "amount_usd": "75000.00",
                "settled_amount": "74900.00",
                "currency": "USD",
                "risk_score": 60,
                "risk_band": "HIGH",
                "compliance_flags": ["ctr_reporting_required"],
            },
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            2,
            results,
        )

        flagged = summary["compliance_flagged"]
        assert len(flagged) == 2
        assert any(f["transaction_id"] == "TXN002" for f in flagged)
        assert any(f["transaction_id"] == "TXN005" for f in flagged)

    def test_summary_no_flagged_when_empty_flags(self, shared_dir: Path, processing_dir: Path):
        """Transactions with empty flags list are not in compliance_flagged."""
        results = [
            {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "1500.00",
                "amount_usd": "1500.00",
                "settled_amount": "1498.50",
                "currency": "USD",
                "risk_score": 5,
                "risk_band": "LOW",
                "compliance_flags": [],  # Empty, not flagged
            }
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            1,
            results,
        )

        flagged = summary["compliance_flagged"]
        assert len(flagged) == 0

    def test_summary_settled_total_usd(self, shared_dir: Path, processing_dir: Path):
        """Summary includes total settled amount in USD."""
        results = [
            {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "1500.00",
                "amount_usd": "1500.00",
                "settled_amount": "1498.50",
                "currency": "USD",
                "risk_score": 5,
                "risk_band": "LOW",
                "compliance_flags": [],
            },
            {
                "transaction_id": "TXN004",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "500.00",
                "amount_usd": "540.00",
                "settled_amount": "539.46",
                "currency": "EUR",
                "risk_score": 55,
                "risk_band": "MEDIUM",
                "compliance_flags": [],
            },
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            2,
            results,
        )

        # 1498.50 + 539.46 = 2037.96
        settled_total = Decimal(summary["settled_total_usd"])
        assert settled_total == Decimal("2037.96")

    def test_summary_totals_by_currency(self, shared_dir: Path, processing_dir: Path):
        """Summary aggregates totals by input currency."""
        results = [
            {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "1500.00",
                "amount_usd": "1500.00",
                "settled_amount": "1498.50",
                "currency": "USD",
                "risk_score": 5,
                "risk_band": "LOW",
                "compliance_flags": [],
            },
            {
                "transaction_id": "TXN004",
                "status": "SETTLED",
                "terminal_stage": "settlement",
                "amount": "500.00",
                "amount_usd": "540.00",
                "settled_amount": "539.46",
                "currency": "EUR",
                "risk_score": 55,
                "risk_band": "MEDIUM",
                "compliance_flags": [],
            },
        ]
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            2,
            results,
        )

        totals = summary["totals_by_currency"]
        assert "USD" in totals
        assert "EUR" in totals
        assert totals["USD"]["count"] == 1
        assert totals["EUR"]["count"] == 1

    def test_summary_duration_seconds(self, shared_dir: Path, processing_dir: Path):
        """Summary includes duration in seconds (string, 2 dp)."""
        results = []
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00.000Z",
            "2026-03-16T10:00:01.234Z",
            0,
            results,
        )

        duration = summary["duration_seconds"]
        assert isinstance(duration, str)
        # Should have 2 decimal places
        assert "." in duration
        parts = duration.split(".")
        assert len(parts[1]) == 2

    def test_summary_empty_results(self, shared_dir: Path, processing_dir: Path):
        """Summary is valid with zero results."""
        results = []
        summary = build_summary(
            shared_dir,
            "run-001",
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            0,
            results,
        )

        assert summary["counts_by_status"]["SETTLED"] == 0
        assert summary["counts_by_status"]["REJECTED"] == 0
        assert summary["settled_total_usd"] == "0.00"
        assert summary["input_count"] == 0


class TestReadResults:
    """Test reading result files from shared/results/."""

    def test_read_results_empty_directory(self, shared_dir: Path):
        """Reading from nonexistent results directory returns empty list."""
        results = read_results(shared_dir)
        assert results == []

    def test_read_results_single_file(self, shared_dir: Path, processing_dir: Path):
        """Read a single result file."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        result = {
            "transaction_id": "TXN001",
            "status": "SETTLED",
            "settled_amount": "1498.50",
        }
        write_json_atomic(results_dir / "TXN001.json", result, processing_dir)

        results = read_results(shared_dir)
        assert len(results) == 1
        assert results[0]["transaction_id"] == "TXN001"

    def test_read_results_excludes_summary(self, shared_dir: Path, processing_dir: Path):
        """read_results excludes run-summary.json."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        result = {
            "transaction_id": "TXN001",
            "status": "SETTLED",
        }
        write_json_atomic(results_dir / "TXN001.json", result, processing_dir)

        summary = {"run_id": "test", "counts_by_status": {"SETTLED": 1}}
        write_json_atomic(results_dir / "run-summary.json", summary, processing_dir)

        results = read_results(shared_dir)
        assert len(results) == 1
        assert results[0]["transaction_id"] == "TXN001"

    def test_read_results_sorted_by_transaction_id(self, shared_dir: Path, processing_dir: Path):
        """read_results returns records sorted by transaction_id."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        write_json_atomic(
            results_dir / "TXN003.json",
            {"transaction_id": "TXN003", "status": "REJECTED"},
            processing_dir,
        )
        write_json_atomic(
            results_dir / "TXN001.json",
            {"transaction_id": "TXN001", "status": "SETTLED"},
            processing_dir,
        )
        write_json_atomic(
            results_dir / "TXN002.json",
            {"transaction_id": "TXN002", "status": "SETTLED"},
            processing_dir,
        )

        results = read_results(shared_dir)
        assert len(results) == 3
        assert results[0]["transaction_id"] == "TXN001"
        assert results[1]["transaction_id"] == "TXN002"
        assert results[2]["transaction_id"] == "TXN003"


class TestRunStage:
    """Test the reporting stage as a whole."""

    def test_run_stage_writes_summary(self, shared_dir: Path, processing_dir: Path):
        """Run stage writes run-summary.json."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        result = {
            "transaction_id": "TXN001",
            "status": "SETTLED",
            "terminal_stage": "settlement",
            "amount": "1500.00",
            "amount_usd": "1500.00",
            "settled_amount": "1498.50",
            "currency": "USD",
            "risk_score": 5,
            "risk_band": "LOW",
            "compliance_flags": [],
        }
        write_json_atomic(results_dir / "TXN001.json", result, processing_dir)

        run_id = "run-001"
        run_stage(
            shared_dir,
            run_id,
            "2026-03-16T10:00:00Z",
            "2026-03-16T10:00:01Z",
            1,
        )

        summary_file = results_dir / "run-summary.json"
        assert summary_file.exists()

        summary = read_json(summary_file)
        assert summary["run_id"] == run_id
        assert summary["counts_by_status"]["SETTLED"] == 1
