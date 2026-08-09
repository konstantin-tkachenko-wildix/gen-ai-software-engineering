#!/usr/bin/env python3
"""Coverage gate — blocks a push when test coverage falls below the threshold.

One policy, two entry points:

* **Claude Code hook** (``PreToolUse``): a tool call arrives as JSON on stdin. Non-``git push``
  commands exit 0 immediately and invisibly. A ``git push`` runs the suite; below threshold exits
  **2**, which tells the harness to block the call and feed stderr back as the reason.
* **Git hook / CLI**: run with ``--cli``. Below threshold exits **1**, which makes
  ``.githooks/pre-push`` reject the push.

Keeping both paths in one file is deliberate: a threshold that lives in two places will eventually
disagree with itself.

Usage::

    python scripts/coverage_gate.py            # hook mode, reads stdin
    python scripts/coverage_gate.py --cli      # git-hook mode
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

THRESHOLD = 80.0
PROJECT_ROOT = Path(__file__).resolve().parent.parent
COVERAGE_JSON = PROJECT_ROOT / "coverage.json"

EXIT_ALLOW = 0
EXIT_BLOCK_HOOK = 2  # PreToolUse: block the tool call, surface stderr to the agent
EXIT_BLOCK_CLI = 1  # pre-push: non-zero rejects the push

# `git push`, `git -C somewhere push`, `git push --force`, but not `git pushd` or a commit message
# that merely mentions pushing.
GIT_PUSH = re.compile(r"\bgit\b(?:\s+-[^\s]+(?:\s+[^\s]+)?)*\s+push\b")


def is_git_push(command: str) -> bool:
    """True if any segment of a possibly-chained shell command is a git push."""
    for segment in re.split(r"&&|\|\||;|\|", command):
        if GIT_PUSH.search(segment.strip()):
            return True
    return False


def measure_coverage() -> tuple[float | None, str]:
    """Run the suite under coverage. Returns (percentage, detail); None means it could not run."""
    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "--cov=pipeline",
                "--cov=orchestrator",
                "--cov=web_api",
                "--cov=mcp",
                f"--cov-report=json:{COVERAGE_JSON}",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=600,
        )
    except FileNotFoundError:
        return None, "python interpreter not found"
    except subprocess.TimeoutExpired:
        return None, "test suite exceeded the 600s timeout"

    # One cleanup path for every outcome — an early return that skips it leaves a stray
    # coverage.json in the working tree, which then shows up as an untracked file.
    try:
        if proc.returncode != 0:
            tail = (proc.stdout or proc.stderr or "").strip().splitlines()[-15:]
            return None, "test suite FAILED:\n" + "\n".join(tail)

        if not COVERAGE_JSON.exists():
            return None, "coverage report was not produced"

        try:
            data = json.loads(COVERAGE_JSON.read_text(encoding="utf-8"))
            return float(data["totals"]["percent_covered"]), ""
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            return None, f"could not read coverage report: {exc}"
    finally:
        COVERAGE_JSON.unlink(missing_ok=True)


def enforce(blocking_exit: int) -> int:
    """Measure and apply the policy. Returns the process exit code."""
    percent, detail = measure_coverage()

    if percent is None:
        # Fail closed. A gate that waves a push through when it cannot measure is not a gate.
        print(f"COVERAGE GATE: cannot verify coverage - {detail}", file=sys.stderr)
        print("Push blocked. Fix the suite, then retry.", file=sys.stderr)
        return blocking_exit

    if percent < THRESHOLD:
        print(
            f"COVERAGE GATE: {percent:.2f}% is below the {THRESHOLD:.0f}% threshold - PUSH BLOCKED.",
            file=sys.stderr,
        )
        print(
            "Add tests until coverage meets the threshold, then push again.\n"
            "See the shortfall with:  python -m pytest --cov --cov-report=term-missing",
            file=sys.stderr,
        )
        return blocking_exit

    print(f"COVERAGE GATE: {percent:.2f}% meets the {THRESHOLD:.0f}% threshold - push allowed.")
    return EXIT_ALLOW


def main() -> int:
    if "--cli" in sys.argv:
        return enforce(EXIT_BLOCK_CLI)

    # Hook mode: a PreToolUse payload on stdin.
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return EXIT_ALLOW  # not a payload we understand; never block on our own confusion

    command = (payload.get("tool_input") or {}).get("command", "")
    if not is_git_push(command):
        return EXIT_ALLOW

    return enforce(EXIT_BLOCK_HOOK)


if __name__ == "__main__":
    sys.exit(main())
