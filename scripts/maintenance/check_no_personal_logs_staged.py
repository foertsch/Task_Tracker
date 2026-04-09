"""Fail a push when personal Task Tracker log files are staged."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def find_blocked_paths(paths: list[str]) -> list[str]:
    blocked: list[str] = []
    for raw_path in paths:
        raw = raw_path.strip()
        if not raw:
            continue
        status, sep, path = raw.partition("\t")
        if sep and status == "D":
            continue
        if not sep:
            path = raw
        name = Path(path).name
        parts = Path(path).parts
        if name == ".gitkeep":
            continue
        if name.startswith(("tasks_", "subtasks_", "workouts_", "workout_sets_")) and name.endswith(".csv"):
            if "logs" in parts or "logs_real" in parts:
                blocked.append(path)
    return sorted(set(blocked))


def _staged_paths() -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--cached", "--name-status"],
        check=True,
        text=True,
        capture_output=True,
    )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def main() -> int:
    blocked = find_blocked_paths(_staged_paths())
    if not blocked:
        return 0

    print("Push blocked: personal Task Tracker log files are staged.", file=sys.stderr)
    for path in blocked:
        print(f" - {path}", file=sys.stderr)
    print("Unstage or remove these files before pushing.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
