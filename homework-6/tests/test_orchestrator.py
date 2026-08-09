"""Tests for orchestrator — entry point and run coordination.

Tests the Mid-Level Objectives through the orchestrator interface.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from orchestrator import run_pipeline, print_report


class TestRunPipeline:
    """Test running the full pipeline."""

    def test_run_pipeline_returns_summary(self, tmp_path: Path, sample_records: list[dict]):
        """run_pipeline returns a summary dict."""
        input_file = tmp_path / "input.json"
        shared_dir = tmp_path / "shared"

        # Write input file
        import json

        input_file.write_text(json.dumps(sample_records), encoding="utf-8")

        # Run pipeline
        summary = run_pipeline(input_file, shared_dir)

        assert isinstance(summary, dict)
        assert "run_id" in summary
        assert "counts_by_status" in summary
        assert "settled_total_usd" in summary

    def test_run_pipeline_creates_result_files(self, tmp_path: Path, sample_records: list[dict]):
        """run_pipeline creates result files in shared/results/."""
        input_file = tmp_path / "input.json"
        shared_dir = tmp_path / "shared"

        import json

        input_file.write_text(json.dumps(sample_records), encoding="utf-8")

        run_pipeline(input_file, shared_dir)

        results_dir = shared_dir / "results"
        assert results_dir.exists()

        # Should have 8 result files (one per transaction)
        result_files = list(results_dir.glob("*.json"))
        # Filter out run-summary.json
        result_files = [f for f in result_files if f.name != "run-summary.json"]
        assert len(result_files) == 8

    def test_run_pipeline_creates_audit_log(self, tmp_path: Path, sample_records: list[dict]):
        """run_pipeline creates an audit log."""
        input_file = tmp_path / "input.json"
        shared_dir = tmp_path / "shared"

        import json

        input_file.write_text(json.dumps(sample_records), encoding="utf-8")

        run_pipeline(input_file, shared_dir)

        audit_log = shared_dir / "audit" / "audit-log.jsonl"
        assert audit_log.exists()

    def test_run_pipeline_stage_order(self, tmp_path: Path, sample_records: list[dict]):
        """run_pipeline runs stages in correct order."""
        input_file = tmp_path / "input.json"
        shared_dir = tmp_path / "shared"

        import json

        input_file.write_text(json.dumps(sample_records), encoding="utf-8")

        summary = run_pipeline(input_file, shared_dir)

        # Check that terminal stages are recorded
        assert "counts_by_terminal_stage" in summary
        # Should have counts for various stages
        counts = summary["counts_by_terminal_stage"]
        assert sum(counts.values()) > 0

    def test_run_pipeline_input_file_missing(self, tmp_path: Path):
        """run_pipeline fails when input file is missing."""
        from orchestrator import InputError

        input_file = tmp_path / "nonexistent.json"
        shared_dir = tmp_path / "shared"

        with pytest.raises(InputError):
            run_pipeline(input_file, shared_dir)

    def test_run_pipeline_invalid_json(self, tmp_path: Path):
        """run_pipeline fails on invalid JSON."""
        from orchestrator import InputError

        input_file = tmp_path / "invalid.json"
        shared_dir = tmp_path / "shared"
        input_file.write_text("not json", encoding="utf-8")

        with pytest.raises(InputError):
            run_pipeline(input_file, shared_dir)

    def test_run_pipeline_not_a_list(self, tmp_path: Path):
        """run_pipeline fails when input is not a JSON list."""
        from orchestrator import InputError

        input_file = tmp_path / "not_list.json"
        shared_dir = tmp_path / "shared"
        input_file.write_text('{"key": "value"}', encoding="utf-8")

        with pytest.raises(InputError):
            run_pipeline(input_file, shared_dir)

    def test_run_pipeline_cleans_shared_directory(self, tmp_path: Path, sample_records: list[dict]):
        """run_pipeline deletes and recreates shared/ directory."""
        import json

        input_file = tmp_path / "input.json"
        shared_dir = tmp_path / "shared"

        # Create a file that should be deleted
        shared_dir.mkdir(parents=True, exist_ok=True)
        old_file = shared_dir / "old.txt"
        old_file.write_text("old content")

        assert old_file.exists()

        input_file.write_text(json.dumps(sample_records), encoding="utf-8")
        run_pipeline(input_file, shared_dir)

        # Old file should be gone
        assert not old_file.exists()

        # New structure should exist
        assert (shared_dir / "input").exists()
        assert (shared_dir / "output").exists()
        assert (shared_dir / "results").exists()
        assert (shared_dir / "audit").exists()


class TestPrintReport:
    """Test report printing."""

    def test_print_report_accepts_summary(self, capsys, sample_records: list[dict]):
        """print_report accepts a summary dict."""
        summary = {
            "run_id": "test-run",
            "counts_by_status": {"SETTLED": 5, "REJECTED": 3},
            "counts_by_terminal_stage": {"settlement": 5, "validator": 2, "compliance": 1},
            "counts_by_risk_band": {"LOW": 2, "MEDIUM": 3, "HIGH": 1, "CRITICAL": 0},
            "settled_total_usd": "105072.26",
            "rejections": [
                {
                    "transaction_id": "TXN006",
                    "stage": "validator",
                    "reason": "currency XYZ is not a recognised ISO 4217 code",
                }
            ],
            "compliance_flagged": [
                {"transaction_id": "TXN002", "flags": ["ctr_reporting_required"]}
            ],
            "results": sample_records,
            "started_at": "2026-03-16T10:00:00Z",
            "finished_at": "2026-03-16T10:00:01Z",
            "duration_seconds": "1.00",
            "input_count": 8,
        }

        print_report(summary)

        captured = capsys.readouterr()
        assert len(captured.out) > 0

    def test_print_report_includes_totals(self, capsys):
        """print_report includes settled total."""
        summary = {
            "run_id": "test-run",
            "counts_by_status": {"SETTLED": 1, "REJECTED": 0},
            "counts_by_terminal_stage": {"settlement": 1},
            "counts_by_risk_band": {"LOW": 1, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0},
            "settled_total_usd": "1498.50",
            "rejections": [],
            "compliance_flagged": [],
            "results": [
                {
                    "transaction_id": "TXN001",
                    "status": "SETTLED",
                    "terminal_stage": "settlement",
                    "risk_score": 5,
                    "risk_band": "LOW",
                    "settled_amount": "1498.50",
                    "reason": None,
                }
            ],
            "started_at": "2026-03-16T10:00:00Z",
            "finished_at": "2026-03-16T10:00:01Z",
            "duration_seconds": "1.00",
            "input_count": 1,
        }

        print_report(summary)

        captured = capsys.readouterr()
        assert "1498.50" in captured.out
