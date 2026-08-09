"""The file-based stage protocol: the inter-stage envelope and atomic file I/O.

Stages never call each other.  They exchange these envelopes through ``shared/``.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from pipeline.audit import ensure_dir as _ensure_dir, reset_dir_cache, utc_now_iso

ENVELOPE_FIELDS = (
    "message_id",
    "timestamp",
    "source_stage",
    "target_stage",
    "message_type",
    "data",
)


def _dump_atomic(path: Path, payload: dict, processing_dir: Path) -> Path:
    """Serialise ``payload`` to a temp file in ``processing_dir`` then rename."""
    path = Path(path)
    processing_dir = Path(processing_dir)
    _ensure_dir(path.parent)
    _ensure_dir(processing_dir)

    temp_path = processing_dir / f"{path.stem}.{uuid.uuid4().hex}.tmp"
    try:
        try:
            handle = temp_path.open("w", encoding="utf-8")
        except FileNotFoundError:
            # The cache was stale: the directory was removed underneath us.
            reset_dir_cache()
            _ensure_dir(path.parent)
            _ensure_dir(processing_dir)
            handle = temp_path.open("w", encoding="utf-8")
        with handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.flush()
        temp_path.replace(path)
    except BaseException:
        if temp_path.exists():
            temp_path.unlink()
        raise
    return path


def write_message(
    path: Path,
    source_stage: str,
    target_stage: str,
    message_type: str,
    data: list[dict],
    processing_dir: Path,
) -> Path:
    """Write a stage envelope atomically to ``path`` and return that path."""
    envelope = {
        "message_id": str(uuid.uuid4()),
        "timestamp": utc_now_iso(),
        "source_stage": source_stage,
        "target_stage": target_stage,
        "message_type": message_type,
        "data": list(data),
    }
    return _dump_atomic(path, envelope, processing_dir)


def read_message(path: Path) -> dict:
    """Read and validate a stage envelope.

    A missing file or a malformed envelope is a hard failure, never a default.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"stage message not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        envelope = json.load(handle)
    if not isinstance(envelope, dict):
        raise ValueError(f"envelope at {path} is not a JSON object")
    missing = [field for field in ENVELOPE_FIELDS if field not in envelope]
    if missing:
        raise ValueError(
            f"envelope at {path} is missing field(s): {', '.join(missing)}"
        )
    if not isinstance(envelope["data"], list):
        raise ValueError(f"envelope at {path} has a non-list data field")
    return envelope


def write_json_atomic(path: Path, payload: dict, processing_dir: Path) -> Path:
    """Atomically write a bare JSON object (result files, run summary)."""
    return _dump_atomic(path, payload, processing_dir)


def read_json(path: Path) -> dict:
    """Read a bare JSON object written by :func:`write_json_atomic`."""
    path = Path(path)
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)
