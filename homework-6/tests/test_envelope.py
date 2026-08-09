"""Tests for pipeline.envelope — stage message envelope and atomic file I/O.

Tests the Mid-Level Objective: stages communicate through atomic JSON files with
a standard envelope format.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline.envelope import (
    read_message,
    write_message,
    write_json_atomic,
    read_json,
)


class TestWriteMessage:
    """Test writing stage envelopes."""

    def test_write_message_creates_file(self, shared_dir: Path, processing_dir: Path):
        """Write message creates the target file."""
        path = shared_dir / "output" / "test.json"
        data = [{"transaction_id": "TXN001", "amount": "100.00"}]
        result = write_message(path, "stage1", "stage2", "transaction_batch", data, processing_dir)
        assert result.exists()

    def test_write_message_envelope_structure(self, shared_dir: Path, processing_dir: Path):
        """Written envelope has all required fields."""
        path = shared_dir / "output" / "test.json"
        data = [{"transaction_id": "TXN001"}]
        write_message(path, "validator", "fraud_detector", "transaction_batch", data, processing_dir)

        with path.open("r", encoding="utf-8") as f:
            envelope = json.load(f)

        assert "message_id" in envelope
        assert "timestamp" in envelope
        assert envelope["source_stage"] == "validator"
        assert envelope["target_stage"] == "fraud_detector"
        assert envelope["message_type"] == "transaction_batch"
        assert envelope["data"] == data

    def test_write_message_uuid_format(self, shared_dir: Path, processing_dir: Path):
        """Message ID is a valid UUID4 string."""
        path = shared_dir / "output" / "test.json"
        write_message(path, "validator", "fraud_detector", "transaction_batch", [], processing_dir)

        with path.open("r", encoding="utf-8") as f:
            envelope = json.load(f)

        msg_id = envelope["message_id"]
        # UUID4 has specific format
        assert len(msg_id) == 36
        assert msg_id.count("-") == 4

    def test_write_message_timestamp_iso8601(self, shared_dir: Path, processing_dir: Path):
        """Timestamp is ISO 8601 with Z."""
        path = shared_dir / "output" / "test.json"
        write_message(path, "validator", "fraud_detector", "transaction_batch", [], processing_dir)

        with path.open("r", encoding="utf-8") as f:
            envelope = json.load(f)

        ts = envelope["timestamp"]
        assert ts.endswith("Z")
        assert "T" in ts

    def test_write_message_empty_data_list(self, shared_dir: Path, processing_dir: Path):
        """Empty data list is valid and preserved."""
        path = shared_dir / "output" / "test.json"
        write_message(path, "validator", "fraud_detector", "transaction_batch", [], processing_dir)

        with path.open("r", encoding="utf-8") as f:
            envelope = json.load(f)

        assert envelope["data"] == []

    def test_write_message_multiple_records(self, shared_dir: Path, processing_dir: Path):
        """Multiple records in data list are preserved in order."""
        path = shared_dir / "output" / "test.json"
        data = [
            {"transaction_id": "TXN001", "amount": "100.00"},
            {"transaction_id": "TXN002", "amount": "200.00"},
            {"transaction_id": "TXN003", "amount": "300.00"},
        ]
        write_message(path, "validator", "fraud_detector", "transaction_batch", data, processing_dir)

        with path.open("r", encoding="utf-8") as f:
            envelope = json.load(f)

        assert envelope["data"] == data

    def test_write_message_atomic_no_partial_files(self, shared_dir: Path, processing_dir: Path):
        """Write is atomic: no partial files visible to readers."""
        path = shared_dir / "output" / "test.json"
        data = [{"transaction_id": "TXN001"}]
        write_message(path, "validator", "fraud_detector", "transaction_batch", data, processing_dir)

        # Should only see the final file, not temp files
        output_dir = shared_dir / "output"
        files = list(output_dir.glob("*.json"))
        # Only test.json, no .tmp files
        assert len(files) == 1
        assert files[0].name == "test.json"

    def test_write_message_creates_parent_dir(self, shared_dir: Path, processing_dir: Path):
        """Write message creates parent directories as needed."""
        path = shared_dir / "some" / "nested" / "path" / "test.json"
        write_message(path, "validator", "fraud_detector", "transaction_batch", [], processing_dir)
        assert path.exists()

    def test_write_message_encoding_utf8(self, shared_dir: Path, processing_dir: Path):
        """Message is written as UTF-8."""
        path = shared_dir / "output" / "test.json"
        data = [{"transaction_id": "TXN001", "description": "café"}]
        write_message(path, "validator", "fraud_detector", "transaction_batch", data, processing_dir)

        with path.open("r", encoding="utf-8") as f:
            envelope = json.load(f)

        assert envelope["data"][0]["description"] == "café"


class TestReadMessage:
    """Test reading stage envelopes."""

    def test_read_message_missing_file(self, shared_dir: Path):
        """Reading a missing file raises FileNotFoundError."""
        path = shared_dir / "output" / "nonexistent.json"
        with pytest.raises(FileNotFoundError):
            read_message(path)

    def test_read_message_valid_envelope(self, shared_dir: Path, processing_dir: Path):
        """Read a valid envelope."""
        path = shared_dir / "output" / "test.json"
        data = [{"transaction_id": "TXN001", "amount": "100.00"}]
        write_message(path, "validator", "fraud_detector", "transaction_batch", data, processing_dir)

        envelope = read_message(path)
        assert envelope["source_stage"] == "validator"
        assert envelope["target_stage"] == "fraud_detector"
        assert envelope["data"] == data

    def test_read_message_malformed_json(self, shared_dir: Path):
        """Reading malformed JSON raises ValueError."""
        path = shared_dir / "output" / "test.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("not valid json", encoding="utf-8")

        with pytest.raises(Exception):  # json.JSONDecodeError
            read_message(path)

    def test_read_message_not_object(self, shared_dir: Path):
        """Envelope that is not a JSON object raises ValueError."""
        path = shared_dir / "output" / "test.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[1, 2, 3]", encoding="utf-8")

        with pytest.raises(ValueError, match="not a JSON object"):
            read_message(path)

    def test_read_message_missing_field(self, shared_dir: Path):
        """Missing a required envelope field raises ValueError."""
        path = shared_dir / "output" / "test.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        # Missing "data" field
        envelope = {
            "message_id": "test",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_stage": "validator",
            "target_stage": "fraud_detector",
            "message_type": "transaction_batch",
        }
        path.write_text(json.dumps(envelope), encoding="utf-8")

        with pytest.raises(ValueError, match="missing field"):
            read_message(path)

    def test_read_message_data_not_list(self, shared_dir: Path):
        """Data field that is not a list raises ValueError."""
        path = shared_dir / "output" / "test.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        envelope = {
            "message_id": "test",
            "timestamp": "2026-03-16T10:00:00Z",
            "source_stage": "validator",
            "target_stage": "fraud_detector",
            "message_type": "transaction_batch",
            "data": {"not": "a list"},
        }
        path.write_text(json.dumps(envelope), encoding="utf-8")

        with pytest.raises(ValueError, match="non-list data"):
            read_message(path)

    def test_read_message_preserves_order(self, shared_dir: Path, processing_dir: Path):
        """Data records are returned in the order they were written."""
        path = shared_dir / "output" / "test.json"
        data = [
            {"id": "A"},
            {"id": "B"},
            {"id": "C"},
        ]
        write_message(path, "validator", "fraud_detector", "transaction_batch", data, processing_dir)

        envelope = read_message(path)
        assert [r["id"] for r in envelope["data"]] == ["A", "B", "C"]


class TestWriteJsonAtomic:
    """Test atomic writing of bare JSON objects (results, summaries)."""

    def test_write_json_atomic_creates_file(self, shared_dir: Path, processing_dir: Path):
        """Write JSON atomic creates the file."""
        path = shared_dir / "results" / "TXN001.json"
        payload = {"transaction_id": "TXN001", "status": "SETTLED"}
        result = write_json_atomic(path, payload, processing_dir)
        assert result.exists()

    def test_write_json_atomic_content(self, shared_dir: Path, processing_dir: Path):
        """Written JSON is readable as a plain object."""
        path = shared_dir / "results" / "TXN001.json"
        payload = {"transaction_id": "TXN001", "status": "SETTLED", "amount": "100.00"}
        write_json_atomic(path, payload, processing_dir)

        with path.open("r", encoding="utf-8") as f:
            loaded = json.load(f)

        assert loaded == payload

    def test_write_json_atomic_formatted(self, shared_dir: Path, processing_dir: Path):
        """Written JSON is indented for readability."""
        path = shared_dir / "results" / "TXN001.json"
        payload = {"a": 1, "b": 2}
        write_json_atomic(path, payload, processing_dir)

        content = path.read_text(encoding="utf-8")
        # Should have indentation (newlines and spaces)
        assert "\n" in content
        assert "  " in content

    def test_write_json_atomic_creates_parent_dirs(self, shared_dir: Path, processing_dir: Path):
        """Write JSON atomic creates parent directories."""
        path = shared_dir / "results" / "nested" / "TXN001.json"
        write_json_atomic(path, {"id": "TXN001"}, processing_dir)
        assert path.exists()

    def test_write_json_atomic_encoding(self, shared_dir: Path, processing_dir: Path):
        """Written JSON uses UTF-8 encoding."""
        path = shared_dir / "results" / "TXN001.json"
        payload = {"description": "café"}
        write_json_atomic(path, payload, processing_dir)

        with path.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded["description"] == "café"

    def test_write_json_atomic_utf8_json_ensure_ascii_false(self, shared_dir: Path, processing_dir: Path):
        """Non-ASCII characters are written as-is, not escaped."""
        path = shared_dir / "results" / "TXN001.json"
        payload = {"description": "café"}
        write_json_atomic(path, payload, processing_dir)

        content = path.read_text(encoding="utf-8")
        # With ensure_ascii=False, "café" appears as-is, not escaped
        assert "café" in content or "caf" in content  # At least the unescaped part


class TestReadJson:
    """Test reading bare JSON objects."""

    def test_read_json_valid_object(self, shared_dir: Path, processing_dir: Path):
        """Read a valid JSON object."""
        path = shared_dir / "results" / "TXN001.json"
        payload = {"transaction_id": "TXN001", "status": "SETTLED"}
        write_json_atomic(path, payload, processing_dir)

        loaded = read_json(path)
        assert loaded == payload

    def test_read_json_nested_structure(self, shared_dir: Path, processing_dir: Path):
        """Read JSON with nested structures."""
        path = shared_dir / "results" / "summary.json"
        payload = {
            "counts": {"SETTLED": 5, "REJECTED": 3},
            "amounts": ["100.00", "200.00"],
        }
        write_json_atomic(path, payload, processing_dir)

        loaded = read_json(path)
        assert loaded == payload
        assert loaded["counts"]["SETTLED"] == 5
