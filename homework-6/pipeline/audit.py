"""Append-only audit trail and the one place account identifiers are masked.

Masking lives here so a call site cannot forget it, per ``AGENTS.md`` section 4.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

AUDIT_DIRNAME = "audit"
AUDIT_FILENAME = "audit-log.jsonl"

VALID_OUTCOMES = ("PASSED", "FLAGGED", "REJECTED", "SETTLED")
REASON_REQUIRED_OUTCOMES = ("FLAGGED", "REJECTED")

_SEPARATORS = ("-", "_")

_ensured_dirs: set[str] = set()


def reset_dir_cache() -> None:
    """Forget which directories are known to exist (the tree was recreated)."""
    _ensured_dirs.clear()


def ensure_dir(directory: Path) -> None:
    """``mkdir -p`` a directory, remembering it so a 10k-record run does not
    issue one syscall per written record."""
    key = str(directory)
    if key not in _ensured_dirs:
        directory.mkdir(parents=True, exist_ok=True)
        _ensured_dirs.add(key)


def utc_now_iso() -> str:
    """Current UTC time as ISO 8601 with a literal ``Z``."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_now_iso_precise() -> str:
    """Current UTC time as ISO 8601 with milliseconds and a literal ``Z``.

    Used for run boundaries so a sub-second run still reports a real duration.
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse_iso_utc(value: str) -> datetime:
    """Parse an ISO 8601 timestamp ending in ``Z`` into an aware datetime."""
    return datetime.fromisoformat(str(value)[:-1] + "+00:00")


def mask_account(account: str | None) -> str:
    """Mask an account identifier: ``ACC-1001`` -> ``ACC-****``.

    Everything up to and including the final ``-`` or ``_`` is preserved and the
    last segment becomes exactly four asterisks.  An account with no separator,
    an empty string, or ``None`` masks to ``****``.
    """
    if not account:
        return "****"
    text = str(account)
    index = max(text.rfind(sep) for sep in _SEPARATORS)
    if index < 0:
        return "****"
    return f"{text[: index + 1]}****"


def audit_path(shared_dir: Path) -> Path:
    """Location of the append-only audit log for ``shared_dir``."""
    return Path(shared_dir) / AUDIT_DIRNAME / AUDIT_FILENAME


def record_audit(
    shared_dir: Path,
    stage: str,
    transaction_id: str,
    outcome: str,
    reason: str | None = None,
    details: dict | None = None,
) -> dict:
    """Append one audit record and return it.

    The log is only ever opened in append mode — never truncated, never
    rewritten in place.
    """
    if outcome not in VALID_OUTCOMES:
        raise ValueError(
            f"outcome {outcome!r} is not one of {', '.join(VALID_OUTCOMES)}"
        )
    if outcome in REASON_REQUIRED_OUTCOMES and not reason:
        raise ValueError(f"outcome {outcome} requires a reason")

    record = {
        "timestamp": utc_now_iso(),
        "stage": stage,
        "transaction_id": transaction_id,
        "outcome": outcome,
        "reason": reason,
        "details": details or {},
    }

    path = audit_path(shared_dir)
    ensure_dir(path.parent)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False))
        handle.write("\n")
    return record


def read_audit(shared_dir: Path) -> list[dict]:
    """Read the audit log back as a list of records (empty when absent)."""
    path = audit_path(shared_dir)
    if not path.exists():
        return []
    records: list[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records
