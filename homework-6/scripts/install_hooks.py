#!/usr/bin/env python3
"""Activate the versioned git hooks in .githooks/.

The hooks are committed at `.githooks/` and git is pointed at them with `core.hooksPath`, so the
file git runs is the same file under review — nothing is copied into `.git/hooks/` and nothing can
drift out of date. Only the config setting needs applying, once per clone, because `core.hooksPath`
is local config and cannot itself be committed.

    python homework-6/scripts/install_hooks.py
    python homework-6/scripts/install_hooks.py --check     # report status, change nothing

Note that `core.hooksPath` is repository-wide: it applies to every branch and directory in this
repo, not only homework-6.
"""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

HOOKS_DIR_NAME = ".githooks"
EXPECTED_HOOKS = ["pre-push"]
SCRIPTS_DIR = Path(__file__).resolve().parent


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=SCRIPTS_DIR)


def repo_root() -> Path:
    result = git("rev-parse", "--show-toplevel")
    if result.returncode != 0:
        sys.exit("not inside a git repository — nothing to activate")
    return Path(result.stdout.strip())


def main() -> int:
    check_only = "--check" in sys.argv
    root = repo_root()
    hooks_dir = root / HOOKS_DIR_NAME

    exit_code = 0

    if not hooks_dir.is_dir():
        print(f"  MISSING  {HOOKS_DIR_NAME}/ not found at {hooks_dir}")
        return 1

    for name in EXPECTED_HOOKS:
        hook = hooks_dir / name
        if not hook.exists():
            print(f"  MISSING  {HOOKS_DIR_NAME}/{name}")
            exit_code = 1
        else:
            print(f"  present  {HOOKS_DIR_NAME}/{name}")
            # Git runs hooks through the shell; on POSIX they must carry the executable bit.
            if not check_only and not hook.stat().st_mode & stat.S_IXUSR:
                hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                print(f"           made executable")

    current = git("config", "--get", "core.hooksPath").stdout.strip()

    if check_only:
        if current == HOOKS_DIR_NAME:
            print(f"  OK  core.hooksPath = {current}")
        elif current:
            print(f"  WRONG  core.hooksPath = {current!r}, expected {HOOKS_DIR_NAME!r}")
            exit_code = 1
        else:
            print("  NOT ACTIVE  core.hooksPath is unset - run without --check to activate")
            exit_code = 1
        return exit_code

    if current != HOOKS_DIR_NAME:
        if git("config", "core.hooksPath", HOOKS_DIR_NAME).returncode != 0:
            print("  FAILED  could not set core.hooksPath")
            return 1
        print(f"  set      core.hooksPath = {HOOKS_DIR_NAME}")
    else:
        print(f"  already  core.hooksPath = {HOOKS_DIR_NAME}")

    if exit_code == 0:
        print("\nCoverage gate active: pushes are blocked below the threshold in "
              "homework-6/scripts/coverage_gate.py.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
