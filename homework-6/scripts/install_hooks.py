#!/usr/bin/env python3
"""Install the versioned git hooks into .git/hooks/.

`.git/hooks/` is not tracked by git, so a committed hook has to be copied into place once per
clone. Run from anywhere:

    python homework-6/scripts/install_hooks.py
    python homework-6/scripts/install_hooks.py --check   # report status, change nothing
"""

from __future__ import annotations

import shutil
import stat
import subprocess
import sys
from pathlib import Path

HOOKS = ["pre-push"]
SCRIPTS_DIR = Path(__file__).resolve().parent


def repo_root() -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        cwd=SCRIPTS_DIR,
    )
    if result.returncode != 0:
        sys.exit("not inside a git repository — nothing to install")
    return Path(result.stdout.strip())


def main() -> int:
    check_only = "--check" in sys.argv
    hooks_dir = repo_root() / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)

    exit_code = 0
    for name in HOOKS:
        source = SCRIPTS_DIR / name
        target = hooks_dir / name

        if not source.exists():
            print(f"  MISSING  {name} — no source at {source}")
            exit_code = 1
            continue

        if check_only:
            if not target.exists():
                print(f"  NOT INSTALLED  {name}")
                exit_code = 1
            elif target.read_text(encoding="utf-8") != source.read_text(encoding="utf-8"):
                print(f"  STALE  {name} — installed copy differs from source; re-run to update")
                exit_code = 1
            else:
                print(f"  OK  {name}")
            continue

        shutil.copyfile(source, target)
        # Git runs hooks via the shell; on POSIX they must be executable.
        target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        print(f"  installed  {name} -> {target}")

    if not check_only and exit_code == 0:
        print("\nCoverage gate active: pushes are blocked below the threshold in "
              "scripts/coverage_gate.py.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
