"""Workout and workout set CRUD operations backed by CSV storage."""

from __future__ import annotations

from datetime import datetime

import pandas as pd

from models.csv_store import (
    WORKOUT_COLUMNS,
    WORKOUT_SET_COLUMNS,
    current_timestamp,
    load_latest,
    normalize,
    save_daily,
)


def calculate_calories(
    workout_type: str,
    exercise: str | None = None,
    reps: int | None = None,
    sets: int | None = None,
    duration: int | None = None,
) -> float | None:
    """Calculate estimated calories burned for a workout."""
    if workout_type == "Home workout" and exercise and reps and sets:
        calories_per_rep = {
            "Pushups": 0.30,
            "Situps": 0.25,
            "Calf raises": 0.11,
            "Biceps curl": 0.13,
            "Squats": 0.20,
        }.get(exercise, 0.15)
        return round(reps * sets * calories_per_rep, 1)

    if workout_type in ("Basketball", "Gym workout") and duration:
        return round(duration * 10.0, 1)

    return None


class WorkoutStore:
    """Manages workouts and workout sets with CSV persistence."""

    def __init__(self, log_dir: str):
        self.log_dir = log_dir
        self._workouts: pd.DataFrame | None = None
        self._workout_sets: pd.DataFrame | None = None

    @property
    def workouts(self) -> pd.DataFrame:
        if self._workouts is None:
            self._workouts = load_latest(self.log_dir, "workouts", WORKOUT_COLUMNS)
            self._deduplicate_ids()
        return self._workouts

    @workouts.setter
    def workouts(self, df: pd.DataFrame):
        self._workouts = normalize(df, WORKOUT_COLUMNS)

    @property
    def workout_sets(self) -> pd.DataFrame:
        if self._workout_sets is None:
            self._workout_sets = load_latest(
                self.log_dir, "workout_sets", WORKOUT_SET_COLUMNS
            )
        return self._workout_sets

    @workout_sets.setter
    def workout_sets(self, df: pd.DataFrame):
        self._workout_sets = normalize(df, WORKOUT_SET_COLUMNS)

    def _deduplicate_ids(self):
        """Ensure all workout_ids are unique, reassigning duplicates."""
        df = self._workouts
        if df.empty:
            return
        ids = df["workout_id"].tolist()
        max_id = max((i for i in ids if pd.notna(i)), default=0)
        seen = set()
        for i, wid in enumerate(ids):
            if pd.isna(wid) or wid == 0 or wid in seen:
                max_id += 1
                ids[i] = max_id
            seen.add(ids[i])
        df["workout_id"] = ids

    def save(self):
        """Persist current state to today's CSV files."""
        save_daily(self.workouts, self.log_dir, "workouts")
        save_daily(self.workout_sets, self.log_dir, "workout_sets")

    # --- Workout CRUD ---

    def add_workout(
        self,
        workout_type: str,
        exercise: str = "",
        reps: int | None = None,
        set_count: int = 0,
        duration: int | None = None,
        notes: str = "",
    ) -> dict | None:
        """Add a new workout. Returns the new workout dict."""
        df = self.workouts

        # Prevent double-add within 2 seconds
        if not df.empty:
            last = df.iloc[-1]
            if (
                last["workout_type"] == workout_type
                and last["exercise"] == exercise
                and pd.notna(last["created_at"])
                and (datetime.now() - last["created_at"].to_pydatetime()).total_seconds() < 2
            ):
                return None

        new_id = 1 if df.empty else int(df["workout_id"].max()) + 1
        calories = calculate_calories(workout_type, exercise, reps, set_count, duration)

        new_row = pd.DataFrame([{
            "workout_id": new_id,
            "workout_type": workout_type,
            "notes": notes.strip(),
            "exercise": exercise,
            "repetitions": reps,
            "set_count": set_count,
            "duration_minutes": duration,
            "calories": calories,
            "done": False,
            "created_at": current_timestamp(),
            "completed_at": pd.NaT,
        }])

        self.workouts = pd.concat([df, new_row], ignore_index=True)

        # Create individual sets for home workouts
        if workout_type == "Home workout" and set_count > 0:
            ws = self.workout_sets
            starting_id = 1 if ws.empty else int(ws["set_id"].max()) + 1
            new_sets = pd.DataFrame([
                {
                    "set_id": starting_id + i,
                    "workout_id": new_id,
                    "label": f"Set {i + 1} - {reps} reps",
                    "done": False,
                    "created_at": current_timestamp(),
                    "completed_at": pd.NaT,
                }
                for i in range(set_count)
            ])
            self.workout_sets = pd.concat([ws, new_sets], ignore_index=True)

        self.save()
        return self.workouts.iloc[-1].to_dict()

    def toggle_workout(self, workout_id: int) -> bool:
        """Toggle a workout's done state."""
        df = self.workouts
        idx = df.index[df["workout_id"] == workout_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        new_done = not bool(df.at[i, "done"])
        df.at[i, "done"] = new_done
        df.at[i, "completed_at"] = current_timestamp() if new_done else pd.NaT
        self.save()
        return new_done

    def delete_workout(self, workout_id: int) -> bool:
        """Delete a workout and its sets."""
        df = self.workouts
        if workout_id not in df["workout_id"].values:
            return False

        self.workouts = df[df["workout_id"] != workout_id].reset_index(drop=True)
        self.workout_sets = self.workout_sets[
            self.workout_sets["workout_id"] != workout_id
        ].reset_index(drop=True)
        self.save()
        return True

    def toggle_workout_set(self, set_id: int) -> bool:
        """Toggle a workout set's done state."""
        ws = self.workout_sets
        idx = ws.index[ws["set_id"] == set_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        new_done = not bool(ws.at[i, "done"])
        ws.at[i, "done"] = new_done
        ws.at[i, "completed_at"] = current_timestamp() if new_done else pd.NaT
        self.save()
        return new_done

    def delete_workout_set(self, set_id: int) -> bool:
        """Delete a workout set and decrement parent set_count."""
        ws = self.workout_sets
        if set_id not in ws["set_id"].values:
            return False

        deleted = ws[ws["set_id"] == set_id].iloc[0]
        self.workout_sets = ws[ws["set_id"] != set_id].reset_index(drop=True)

        # Decrement parent set_count
        wk = self.workouts
        wid = deleted["workout_id"]
        idx = wk.index[wk["workout_id"] == wid]
        if len(idx) == 1 and wk.at[idx[0], "set_count"] > 0:
            wk.at[idx[0], "set_count"] = wk.at[idx[0], "set_count"] - 1

        self.save()
        return True

    # --- Filtered views ---

    def get_today(self) -> pd.DataFrame:
        """Get workouts created today that are not done."""
        today = pd.Timestamp.now().normalize()
        df = self.workouts.copy()
        return df[
            (df["created_at"].dt.normalize() == today) & ~df["done"]
        ]

    def get_completed_today(self) -> pd.DataFrame:
        """Get workouts completed today."""
        today = pd.Timestamp.now().normalize()
        df = self.workouts.copy()
        return df[
            df["done"]
            & df["completed_at"].notna()
            & (df["completed_at"].dt.normalize() == today)
        ]

    def get_sets_for(self, workout_id: int) -> pd.DataFrame:
        """Get all sets for a given workout."""
        return self.workout_sets[self.workout_sets["workout_id"] == workout_id]
