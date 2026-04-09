"""Tests for analytics helpers."""

from __future__ import annotations

import pandas as pd

from models.csv_store import WORKOUT_COLUMNS, normalize
from routes.analytics import (
    _build_cumulative_workout_series,
    _line_cutout_style,
    _workout_bar_geometry,
)


class TestWorkoutAnalytics:
    def test_line_cutout_style_uses_wider_mask_and_positive_offset(self):
        cutout_width, visible_width, upward_offset = _line_cutout_style(dark=True)

        assert cutout_width > visible_width
        assert upward_offset > 0

    def test_workout_bar_geometry_trims_bar_below_cumulative_line(self):
        bar = {
            "calories": 50.0,
            "cumulative_before": 80.0,
            "cumulative_after": 130.0,
        }

        bottom, height = _workout_bar_geometry(bar, ymax=130.0)

        assert bottom == 80.0
        assert height < 50.0
        assert bottom + height < 130.0

    def test_workout_bar_geometry_keeps_small_bars_visible(self):
        bar = {
            "calories": 2.0,
            "cumulative_before": 10.0,
            "cumulative_after": 12.0,
        }

        bottom, height = _workout_bar_geometry(bar, ymax=100.0)

        assert bottom == 10.0
        assert height > 0.0
        assert bottom + height < 12.0

    def test_build_cumulative_workout_series_handles_empty_input(self):
        workouts = normalize(None, WORKOUT_COLUMNS)
        date_range = pd.date_range("2026-03-20", "2026-03-22", freq="D")

        bars, cumulative_by_day = _build_cumulative_workout_series(workouts, date_range)

        assert bars == []
        assert cumulative_by_day == [0.0, 0.0, 0.0]

    def test_build_cumulative_workout_series_uses_cumulative_totals(self):
        workouts = pd.DataFrame(
            [
                {
                    "workout_id": 1,
                    "workout_type": "Home workout",
                    "notes": "",
                    "exercise": "Pushups",
                    "repetitions": 10,
                    "set_count": 3,
                    "duration_minutes": pd.NA,
                    "calories": 30.0,
                    "done": False,
                    "created_at": "2026-03-20 08:00:00",
                    "completed_at": pd.NaT,
                },
                {
                    "workout_id": 2,
                    "workout_type": "Basketball",
                    "notes": "",
                    "exercise": "",
                    "repetitions": pd.NA,
                    "set_count": 0,
                    "duration_minutes": 5,
                    "calories": 50.0,
                    "done": False,
                    "created_at": "2026-03-20 12:00:00",
                    "completed_at": pd.NaT,
                },
                {
                    "workout_id": 3,
                    "workout_type": "Gym workout",
                    "notes": "",
                    "exercise": "",
                    "repetitions": pd.NA,
                    "set_count": 0,
                    "duration_minutes": 4,
                    "calories": 40.0,
                    "done": False,
                    "created_at": "2026-03-21 09:30:00",
                    "completed_at": pd.NaT,
                },
            ]
        )
        workouts = normalize(workouts, WORKOUT_COLUMNS)
        date_range = pd.date_range("2026-03-20", "2026-03-21", freq="D")

        bars, cumulative_by_day = _build_cumulative_workout_series(workouts, date_range)

        assert [bar["cumulative_after"] for bar in bars] == [30.0, 80.0, 120.0]
        assert [bar["cumulative_before"] for bar in bars] == [0.0, 30.0, 80.0]
        assert cumulative_by_day == [80.0, 120.0]

    def test_build_cumulative_workout_series_deduplicates_workout_ids(self):
        workouts = pd.DataFrame(
            [
                {
                    "workout_id": 1,
                    "workout_type": "Home workout",
                    "notes": "",
                    "exercise": "Pushups",
                    "repetitions": 10,
                    "set_count": 3,
                    "duration_minutes": pd.NA,
                    "calories": 20.0,
                    "done": False,
                    "created_at": "2026-03-20 08:00:00",
                    "completed_at": pd.NaT,
                },
                {
                    "workout_id": 1,
                    "workout_type": "Home workout",
                    "notes": "",
                    "exercise": "Pushups",
                    "repetitions": 10,
                    "set_count": 3,
                    "duration_minutes": pd.NA,
                    "calories": 35.0,
                    "done": False,
                    "created_at": "2026-03-20 08:30:00",
                    "completed_at": pd.NaT,
                },
            ]
        )
        workouts = normalize(workouts, WORKOUT_COLUMNS)
        date_range = pd.date_range("2026-03-20", "2026-03-20", freq="D")

        bars, cumulative_by_day = _build_cumulative_workout_series(workouts, date_range)

        assert len(bars) == 1
        assert bars[0]["calories"] == 35.0
        assert bars[0]["cumulative_after"] == 35.0
        assert cumulative_by_day == [35.0]

    def test_build_cumulative_workout_series_keeps_zero_calorie_workouts(self):
        workouts = pd.DataFrame(
            [
                {
                    "workout_id": 1,
                    "workout_type": "Gym workout",
                    "notes": "",
                    "exercise": "",
                    "repetitions": pd.NA,
                    "set_count": 0,
                    "duration_minutes": 0,
                    "calories": 0.0,
                    "done": False,
                    "created_at": "2026-03-20 08:00:00",
                    "completed_at": pd.NaT,
                }
            ]
        )
        workouts = normalize(workouts, WORKOUT_COLUMNS)
        date_range = pd.date_range("2026-03-20", "2026-03-20", freq="D")

        bars, cumulative_by_day = _build_cumulative_workout_series(workouts, date_range)

        assert len(bars) == 1
        assert bars[0]["calories"] == 0.0
        assert bars[0]["cumulative_after"] == 0.0
        assert cumulative_by_day == [0.0]
