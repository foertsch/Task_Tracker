"""Backfill historical workout calories using the current calorie model."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import LOG_DIR
from models.workouts import backfill_workout_calories


def main() -> int:
    updated_files = backfill_workout_calories(LOG_DIR)
    print(f"Updated {len(updated_files)} workout log files.")
    for path in updated_files:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
