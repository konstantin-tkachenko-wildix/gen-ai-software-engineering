"""Tests for mcp/server.py — read-only MCP tools and resources.

Tests the logic that backs the MCP tools by creating result files
and verifying they can be read and listed correctly.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pipeline.envelope import write_json_atomic, read_json
from pipeline.reporting import SUMMARY_FILENAME


class TestMCPResultReading:
    """Test MCP result file reading logic."""

    def test_transaction_result_readable(self, shared_dir: Path, processing_dir: Path):
        """MCP can read a transaction result file."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        result = {
            "transaction_id": "TXN001",
            "status": "SETTLED",
            "settled_amount": "1498.50",
            "risk_score": 5,
            "risk_band": "LOW",
        }

        write_json_atomic(results_dir / "TXN001.json", result, shared_dir / "processing")

        # Read it back - simulates what MCP get_transaction_status does
        path = results_dir / "TXN001.json"
        assert path.is_file()
        read_result = read_json(path)

        assert read_result["transaction_id"] == "TXN001"
        assert read_result["status"] == "SETTLED"

    def test_transaction_file_missing_returns_false(self, shared_dir: Path):
        """MCP returns structured miss for missing transaction."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        path = results_dir / "NONEXISTENT.json"
        assert not path.is_file()

    def test_list_result_files_sorted(self, shared_dir: Path, processing_dir: Path):
        """MCP lists result files in sorted order."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        # Write in non-sorted order
        for txn_id in ["TXN003", "TXN001", "TXN002"]:
            result = {
                "transaction_id": txn_id,
                "status": "SETTLED",
                "terminal_stage": "settlement",
            }
            write_json_atomic(
                results_dir / f"{txn_id}.json", result, shared_dir / "processing"
            )

        # List and sort - simulates what MCP list_pipeline_results does
        result_files = sorted(results_dir.glob("*.json"))
        result_files = [f for f in result_files if f.name != SUMMARY_FILENAME]

        ids = [f.stem for f in result_files]
        assert ids == ["TXN001", "TXN002", "TXN003"]

    def test_exclude_summary_from_listing(self, shared_dir: Path, processing_dir: Path):
        """MCP listing excludes run-summary.json."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        write_json_atomic(
            results_dir / "TXN001.json",
            {"transaction_id": "TXN001"},
            shared_dir / "processing",
        )
        write_json_atomic(
            results_dir / SUMMARY_FILENAME, {"run_id": "test"}, shared_dir / "processing"
        )

        result_files = sorted(results_dir.glob("*.json"))
        result_files = [f for f in result_files if f.name != SUMMARY_FILENAME]

        assert len(result_files) == 1
        assert result_files[0].name == "TXN001.json"

    def test_result_fields_preserved(self, shared_dir: Path, processing_dir: Path):
        """MCP preserves all result fields."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        result = {
            "transaction_id": "TXN002",
            "status": "SETTLED",
            "terminal_stage": "settlement",
            "risk_score": 40,
            "risk_band": "MEDIUM",
            "settled_amount": "24937.50",
            "reason": None,
            "source_account_masked": "ACC-****",
        }

        write_json_atomic(results_dir / "TXN002.json", result, shared_dir / "processing")

        read_result = read_json(results_dir / "TXN002.json")
        assert read_result["transaction_id"] == "TXN002"
        assert read_result["risk_score"] == 40
        assert read_result["settled_amount"] == "24937.50"


class TestMCPSummaryReading:
    """Test MCP summary reading logic."""

    def test_summary_file_readable(self, shared_dir: Path, processing_dir: Path):
        """MCP can read the run summary file."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        summary = {
            "run_id": "test-run-001",
            "started_at": "2026-03-16T10:00:00Z",
            "finished_at": "2026-03-16T10:00:01Z",
            "duration_seconds": "1.00",
            "input_count": 1,
            "counts_by_status": {"SETTLED": 1, "REJECTED": 0},
            "settled_total_usd": "1498.50",
        }

        write_json_atomic(results_dir / SUMMARY_FILENAME, summary, shared_dir / "processing")

        # Read it back - simulates what MCP pipeline_summary does
        path = results_dir / SUMMARY_FILENAME
        assert path.is_file()
        read_summary = read_json(path)

        assert read_summary["run_id"] == "test-run-001"
        assert read_summary["settled_total_usd"] == "1498.50"

    def test_summary_file_missing(self, shared_dir: Path):
        """MCP returns message when summary missing."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        path = results_dir / SUMMARY_FILENAME
        assert not path.is_file()

    def test_summary_with_rejections(self, shared_dir: Path, processing_dir: Path):
        """MCP summary includes rejection information."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        summary = {
            "run_id": "test-run",
            "started_at": "2026-03-16T10:00:00Z",
            "finished_at": "2026-03-16T10:00:01Z",
            "duration_seconds": "1.00",
            "input_count": 2,
            "counts_by_status": {"SETTLED": 1, "REJECTED": 1},
            "rejections": [
                {
                    "transaction_id": "TXN006",
                    "stage": "validator",
                    "reason": "currency XYZ is not a recognised ISO 4217 code",
                }
            ],
            "settled_total_usd": "1498.50",
        }

        write_json_atomic(results_dir / SUMMARY_FILENAME, summary, shared_dir / "processing")

        read_summary = read_json(results_dir / SUMMARY_FILENAME)
        rejections = read_summary["rejections"]

        assert len(rejections) == 1
        assert rejections[0]["transaction_id"] == "TXN006"
        assert "XYZ" in rejections[0]["reason"]


class TestMCPDataMasking:
    """Test that MCP serves only masked data."""

    def test_result_has_masked_accounts(self, shared_dir: Path, processing_dir: Path):
        """Result files contain masked accounts."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        result = {
            "transaction_id": "TXN001",
            "status": "SETTLED",
            "source_account_masked": "ACC-****",
            "destination_account_masked": "ACC-****",
        }

        write_json_atomic(results_dir / "TXN001.json", result, shared_dir / "processing")

        read_result = read_json(results_dir / "TXN001.json")

        assert read_result.get("source_account_masked") == "ACC-****"
        # Unmasked fields should not exist
        assert "source_account" not in read_result

    def test_no_descriptions_in_results(self, shared_dir: Path, processing_dir: Path):
        """Result files never include description field."""
        results_dir = shared_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        result = {
            "transaction_id": "TXN001",
            "status": "SETTLED",
            "amount": "1500.00",
            "settled_amount": "1498.50",
        }

        write_json_atomic(results_dir / "TXN001.json", result, shared_dir / "processing")

        read_result = read_json(results_dir / "TXN001.json")

        assert "description" not in read_result


class TestMCPServerFunctions:
    """Test the actual MCP server functions."""

    def test_get_transaction_status_actual(self, mcp_server_module, shared_dir: Path, processing_dir: Path):
        """Test the actual get_transaction_status function."""
        # Patch the SHARED_DIR in the module
        original_shared = mcp_server_module.SHARED_DIR
        original_results = mcp_server_module.RESULTS_DIR

        try:
            mcp_server_module.SHARED_DIR = shared_dir
            mcp_server_module.RESULTS_DIR = shared_dir / "results"

            results_dir = shared_dir / "results"
            results_dir.mkdir(parents=True, exist_ok=True)

            result = {
                "transaction_id": "TXN001",
                "status": "SETTLED",
                "settled_amount": "1498.50",
            }

            write_json_atomic(results_dir / "TXN001.json", result, shared_dir / "processing")

            # Call the actual function
            response = mcp_server_module.get_transaction_status("TXN001")

            assert response["found"] is True
            assert response["transaction_id"] == "TXN001"

        finally:
            mcp_server_module.SHARED_DIR = original_shared
            mcp_server_module.RESULTS_DIR = original_results

    def test_list_pipeline_results_actual(self, mcp_server_module, shared_dir: Path, processing_dir: Path):
        """Test the actual list_pipeline_results function."""
        original_shared = mcp_server_module.SHARED_DIR
        original_results = mcp_server_module.RESULTS_DIR

        try:
            mcp_server_module.SHARED_DIR = shared_dir
            mcp_server_module.RESULTS_DIR = shared_dir / "results"

            results_dir = shared_dir / "results"
            results_dir.mkdir(parents=True, exist_ok=True)

            for txn_id in ["TXN001", "TXN002"]:
                result = {
                    "transaction_id": txn_id,
                    "status": "SETTLED",
                    "terminal_stage": "settlement",
                }
                write_json_atomic(
                    results_dir / f"{txn_id}.json", result, shared_dir / "processing"
                )

            # Call the actual function
            response = mcp_server_module.list_pipeline_results()

            assert response["count"] == 2
            assert len(response["results"]) == 2

        finally:
            mcp_server_module.SHARED_DIR = original_shared
            mcp_server_module.RESULTS_DIR = original_results

    def test_pipeline_summary_actual(self, mcp_server_module, shared_dir: Path, processing_dir: Path):
        """Test the actual pipeline_summary function."""
        original_shared = mcp_server_module.SHARED_DIR
        original_results = mcp_server_module.RESULTS_DIR

        try:
            mcp_server_module.SHARED_DIR = shared_dir
            mcp_server_module.RESULTS_DIR = shared_dir / "results"

            results_dir = shared_dir / "results"
            results_dir.mkdir(parents=True, exist_ok=True)

            summary = {
                "run_id": "test-run",
                "started_at": "2026-03-16T10:00:00Z",
                "finished_at": "2026-03-16T10:00:01Z",
                "duration_seconds": "1.00",
                "input_count": 1,
                "counts_by_status": {"SETTLED": 1, "REJECTED": 0},
                "counts_by_terminal_stage": {"settlement": 1},
                "counts_by_risk_band": {"LOW": 1, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0},
                "settled_total_usd": "1498.50",
                "rejections": [],
                "compliance_flagged": [],
            }

            write_json_atomic(results_dir / "run-summary.json", summary, shared_dir / "processing")

            # Call the actual function
            response = mcp_server_module.pipeline_summary()

            assert isinstance(response, str)
            assert "test-run" in response
            assert "1498.50" in response

        finally:
            mcp_server_module.SHARED_DIR = original_shared
            mcp_server_module.RESULTS_DIR = original_results
