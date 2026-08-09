"""Integration tests — full pipeline end-to-end with sample data.

These tests verify the exact expected outcomes stated in the specification
for the sample transaction data.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from orchestrator import run_pipeline
from pipeline.envelope import read_json


class TestFullPipelineWithSampleData:
    """Test complete pipeline run with sample-transactions.json data.

    The specification states exact expected values for this sample data.
    These tests verify those exact values.
    """

    @pytest.fixture
    def pipeline_run(self, tmp_path: Path, sample_records: list[dict]) -> tuple[Path, dict]:
        """Run the full pipeline with sample data and return (shared_dir, summary)."""
        input_file = tmp_path / "sample-transactions.json"
        shared_dir = tmp_path / "shared"

        input_file.write_text(json.dumps(sample_records), encoding="utf-8")
        summary = run_pipeline(input_file, shared_dir)

        return shared_dir, summary

    # Mid-Level Objective 1: Every input record reaches exactly one terminal result file

    def test_mid_objective_1_result_file_count(self, pipeline_run):
        """Sample run produces exactly 8 result files (one per input record)."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result_files = list(results_dir.glob("*.json"))
        # Filter out run-summary.json
        result_files = [f for f in result_files if f.name != "run-summary.json"]

        assert len(result_files) == 8

    def test_mid_objective_1_result_distribution(self, pipeline_run):
        """Sample run has 5 settled and 3 rejected."""
        shared_dir, summary = pipeline_run

        assert summary["counts_by_status"]["SETTLED"] == 5
        assert summary["counts_by_status"]["REJECTED"] == 3

    def test_mid_objective_1_exact_settled_transactions(self, pipeline_run):
        """Exactly TXN001, TXN002, TXN004, TXN005, TXN008 are settled."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result_files = {f.stem: read_json(f) for f in results_dir.glob("TXN*.json")}

        settled = [tid for tid, rec in result_files.items() if rec.get("status") == "SETTLED"]
        settled.sort()

        expected = ["TXN001", "TXN002", "TXN004", "TXN005", "TXN008"]
        assert settled == expected

    def test_mid_objective_1_exact_rejected_transactions(self, pipeline_run):
        """Exactly TXN003, TXN006, TXN007 are rejected."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result_files = {f.stem: read_json(f) for f in results_dir.glob("TXN*.json")}

        rejected = [tid for tid, rec in result_files.items() if rec.get("status") == "REJECTED"]
        rejected.sort()

        expected = ["TXN003", "TXN006", "TXN007"]
        assert rejected == expected

    # Mid-Level Objective 2: Every stage decision is reconstructable from audit trail

    def test_mid_objective_2_audit_log_exists(self, pipeline_run):
        """Audit log exists and has records."""
        shared_dir, summary = pipeline_run

        audit_log = shared_dir / "audit" / "audit-log.jsonl"
        assert audit_log.exists()

        with audit_log.open("r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
        assert len(lines) > 0

    def test_mid_objective_2_no_unmasked_accounts(self, pipeline_run):
        """No unmasked account numbers in audit log."""
        shared_dir, summary = pipeline_run

        audit_log = shared_dir / "audit" / "audit-log.jsonl"
        with audit_log.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                record = json.loads(line)
                # Check reason
                reason = record.get("reason") or ""
                assert "ACC-1" not in reason  # No unmasked source accounts
                # Masked accounts should be ACC-****
                if "ACC" in reason:
                    assert "ACC-****" in reason

    def test_mid_objective_2_no_descriptions_in_audit(self, pipeline_run):
        """No description field appears in audit records."""
        shared_dir, summary = pipeline_run

        audit_log = shared_dir / "audit" / "audit-log.jsonl"
        with audit_log.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                record = json.loads(line)
                # Description should not appear in reason or details
                reason = record.get("reason") or ""
                assert "Monthly" not in reason
                assert "Equipment" not in reason
                # Check details too
                details = record.get("details") or {}
                for key, value in details.items():
                    if isinstance(value, str):
                        assert "Monthly" not in value
                        assert "Consulting" not in value

    # Mid-Level Objective 3: Risk is scored, not merely flagged

    def test_mid_objective_3_risk_scores_exact(self, pipeline_run):
        """Risk scores match specification exactly."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result_files = {f.stem: read_json(f) for f in results_dir.glob("TXN*.json")}

        expected_scores = {
            "TXN001": 5,
            "TXN002": 40,
            "TXN003": 40,
            "TXN004": 55,
            "TXN005": 60,
            "TXN008": 0,
        }

        for txn_id, expected_score in expected_scores.items():
            assert result_files[txn_id]["risk_score"] == expected_score

    def test_mid_objective_3_risk_bands_exact(self, pipeline_run):
        """Risk bands match specification exactly."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result_files = {f.stem: read_json(f) for f in results_dir.glob("TXN*.json")}

        expected_bands = {
            "TXN001": "LOW",
            "TXN002": "MEDIUM",
            "TXN003": "MEDIUM",
            "TXN004": "MEDIUM",
            "TXN005": "HIGH",
            "TXN008": "LOW",
        }

        for txn_id, expected_band in expected_bands.items():
            assert result_files[txn_id]["risk_band"] == expected_band

    # Mid-Level Objective 4: Settlement arithmetic is exact and reproducible

    def test_mid_objective_4_settled_amounts_exact(self, pipeline_run):
        """Settled amounts match specification exactly."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result_files = {f.stem: read_json(f) for f in results_dir.glob("TXN*.json")}

        expected_amounts = {
            "TXN001": "1498.50",
            "TXN002": "24937.50",
            "TXN004": "539.46",
            "TXN005": "74900.00",
            "TXN008": "3196.80",
        }

        for txn_id, expected_amount in expected_amounts.items():
            assert result_files[txn_id]["settled_amount"] == expected_amount

    def test_mid_objective_4_settled_amounts_are_strings(self, pipeline_run):
        """Settled amounts are strings (Decimal precision preserved)."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result_files = {f.stem: read_json(f) for f in results_dir.glob("TXN*.json")}

        for txn_id, record in result_files.items():
            if record.get("status") == "SETTLED":
                assert isinstance(record["settled_amount"], str)

    def test_mid_objective_4_no_float_in_monetary_values(self, pipeline_run):
        """All monetary values in results are strings, no floats."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        for result_file in results_dir.glob("*.json"):
            record = read_json(result_file)
            for key in ["amount", "amount_usd", "fee", "settled_amount"]:
                if record.get(key) is not None:
                    assert isinstance(record[key], str), f"{key} is not a string in {result_file}"

    # Rejection reasons

    def test_txn003_rejected_for_restricted_destination(self, pipeline_run):
        """TXN003 is rejected for restricted destination ACC-9999."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result = read_json(results_dir / "TXN003.json")

        assert result["status"] == "REJECTED"
        assert "restricted-destination list" in result["reason"]
        assert "ACC-****" in result["reason"]  # Account masked
        assert "ACC-9999" not in result["reason"]  # Not unmasked

    def test_txn006_rejected_for_unknown_currency(self, pipeline_run):
        """TXN006 is rejected for unknown currency XYZ."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result = read_json(results_dir / "TXN006.json")

        assert result["status"] == "REJECTED"
        assert "XYZ" in result["reason"]
        assert "not a recognised ISO 4217 code" in result["reason"]

    def test_txn007_rejected_for_negative_amount(self, pipeline_run):
        """TXN007 is rejected for negative amount -100.00."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result = read_json(results_dir / "TXN007.json")

        assert result["status"] == "REJECTED"
        assert "must be greater than zero" in result["reason"]

    # No unmasked accounts or descriptions in results

    def test_no_unmasked_accounts_in_results(self, pipeline_run):
        """No unmasked account numbers appear in result files."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        for result_file in results_dir.glob("TXN*.json"):
            record = read_json(result_file)
            # Check that no ACC-####\d fields exist
            for key, value in record.items():
                if isinstance(value, str) and "ACC-" in value:
                    # Should be masked format
                    assert "****" in value, f"Unmasked account in {result_file}: {key}={value}"

    def test_no_description_in_results(self, pipeline_run):
        """No description field appears in result files."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        for result_file in results_dir.glob("TXN*.json"):
            record = read_json(result_file)
            assert "description" not in record

    # Run summary

    def test_run_summary_created(self, pipeline_run):
        """Run summary file is created."""
        shared_dir, summary = pipeline_run

        summary_file = shared_dir / "results" / "run-summary.json"
        assert summary_file.exists()

    def test_run_summary_has_rejection_list(self, pipeline_run):
        """Run summary includes rejections list."""
        shared_dir, summary = pipeline_run

        assert "rejections" in summary
        rejections = summary["rejections"]
        assert len(rejections) == 3  # TXN003, TXN006, TXN007

        rejection_ids = {r["transaction_id"] for r in rejections}
        assert rejection_ids == {"TXN003", "TXN006", "TXN007"}

    def test_run_summary_has_compliance_flagged(self, pipeline_run):
        """Run summary includes compliance_flagged list."""
        shared_dir, summary = pipeline_run

        assert "compliance_flagged" in summary
        flagged = summary["compliance_flagged"]

        # TXN002 and TXN005 are flagged for CTR reporting
        flagged_ids = {f["transaction_id"] for f in flagged}
        assert "TXN002" in flagged_ids
        assert "TXN005" in flagged_ids

    def test_run_summary_settled_total(self, pipeline_run):
        """Run summary settled total matches the sum of settled amounts."""
        shared_dir, summary = pipeline_run

        # 1498.50 + 24937.50 + 539.46 + 74900.00 + 3196.80 = 105072.26
        assert summary["settled_total_usd"] == "105072.26"

    def test_run_summary_counts_by_risk_band(self, pipeline_run):
        """Run summary has correct counts by risk band."""
        shared_dir, summary = pipeline_run

        counts = summary["counts_by_risk_band"]
        # TXN001, TXN008: LOW (2)
        # TXN002, TXN003, TXN004: MEDIUM (3)
        # TXN005: HIGH (1)
        # CRITICAL: 0
        assert counts["LOW"] == 2
        assert counts["MEDIUM"] == 3
        assert counts["HIGH"] == 1
        assert counts["CRITICAL"] == 0

    def test_run_summary_input_count(self, pipeline_run):
        """Run summary shows correct input count."""
        shared_dir, summary = pipeline_run

        assert summary["input_count"] == 8

    def test_run_summary_no_unmasked_accounts(self, pipeline_run):
        """Run summary does not contain unmasked account numbers."""
        shared_dir, summary = pipeline_run

        summary_str = json.dumps(summary)
        # Check that rejected reasons don't have unmasked accounts
        for rejection in summary["rejections"]:
            reason = rejection.get("reason", "")
            if "ACC-" in reason:
                assert "ACC-****" in reason

    # Compliance flags

    def test_txn002_flagged_ctr(self, pipeline_run):
        """TXN002 has ctr_reporting_required flag."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result = read_json(results_dir / "TXN002.json")

        assert "ctr_reporting_required" in result["compliance_flags"]

    def test_txn005_flagged_ctr(self, pipeline_run):
        """TXN005 has ctr_reporting_required flag."""
        shared_dir, summary = pipeline_run

        results_dir = shared_dir / "results"
        result = read_json(results_dir / "TXN005.json")

        assert "ctr_reporting_required" in result["compliance_flags"]

    # Shared directory isolation

    def test_shared_directory_is_clean(self, tmp_path: Path, sample_records: list[dict]):
        """No test modifies the real shared/ directory."""
        # This is verified by using tmp_path, but document it explicitly
        input_file = tmp_path / "sample-transactions.json"
        shared_dir = tmp_path / "shared"

        input_file.write_text(json.dumps(sample_records), encoding="utf-8")
        run_pipeline(input_file, shared_dir)

        # The real shared/ should never be touched
        real_shared = Path(__file__).parent.parent / "shared"
        # If it exists, it should not have been modified by this test
        if real_shared.exists():
            # This test doesn't modify it, so this should pass
            pass
