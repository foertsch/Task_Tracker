"""Workout and workout set CRUD operations backed by CSV storage."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from models.csv_store import (
    TIMESTAMP_FORMAT,
    WORKOUT_COLUMNS,
    WORKOUT_SET_COLUMNS,
    current_timestamp,
    load_latest,
    normalize,
    save_daily,
)

STANDARD_MET_DIVISOR = 200.0
STANDARD_MET_OXYGEN = 3.5
BASKETBALL_GENERAL_MET = 7.5
ROWING_VIGOROUS_MET = 7.3
HOME_EXERCISE_METS = {
    "Pushups": 7.5,
    "Situps": 7.5,
    "Squats": 5.0,
    "Calf raises": 3.0,
    "Biceps curl": 3.5,
}
HOME_EXERCISE_SECONDS_PER_REP = {
    "Pushups": 3.0,
    "Situps": 3.0,
    "Squats": 4.0,
    "Calf raises": 2.0,
    "Biceps curl": 3.0,
}
PULL_UP_MET = 7.5
PULL_UP_SECONDS_PER_REP = 3.0
ROWING_MINUTES_PER_KM = 5.0


def _met_calories_per_minute(met: float, body_weight_kg: float = 100.0) -> float:
    """Estimate calories per minute from a standard Compendium MET value."""
    return met * STANDARD_MET_OXYGEN * body_weight_kg / STANDARD_MET_DIVISOR


def _rep_based_calories(
    met: float,
    reps: int,
    sets: int,
    seconds_per_rep: float,
    body_weight_kg: float = 100.0,
) -> float:
    """Estimate calories for rep-based exercises from MET and active time."""
    total_minutes = reps * sets * seconds_per_rep / 60.0
    return round(total_minutes * _met_calories_per_minute(met, body_weight_kg), 1)


def calculate_calories(
    workout_type: str,
    exercise: str | None = None,
    reps: int | None = None,
    sets: int | None = None,
    duration: int | None = None,
    distance_km: float | None = None,
) -> float | None:
    """Calculate estimated calories burned for a workout."""
    if workout_type == "Home workout" and exercise and reps and sets:
        met = HOME_EXERCISE_METS.get(exercise, 3.0)
        seconds_per_rep = HOME_EXERCISE_SECONDS_PER_REP.get(exercise, 3.0)
        return _rep_based_calories(met, reps, sets, seconds_per_rep)

    if workout_type == "Gym workout" and exercise == "Pull ups" and reps and sets:
        return _rep_based_calories(PULL_UP_MET, reps, sets, PULL_UP_SECONDS_PER_REP)

    if workout_type == "Gym workout" and exercise == "Rowing" and distance_km:
        calories_per_km = ROWING_MINUTES_PER_KM * _met_calories_per_minute(ROWING_VIGOROUS_MET)
        return round(distance_km * calories_per_km, 1)

    if workout_type == "Basketball" and duration:
        return round(duration * _met_calories_per_minute(BASKETBALL_GENERAL_MET), 1)

    return None


def recalculate_workout_calories_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Recalculate calories for a normalized workouts dataframe."""
    if df.empty:
        return df.copy()

    updated = df.copy()
    updated["calories"] = updated.apply(
        lambda row: calculate_calories(
            row["workout_type"],
            row["exercise"] if pd.notna(row["exercise"]) else "",
            int(row["repetitions"]) if pd.notna(row["repetitions"]) else None,
            int(row["set_count"]) if pd.notna(row["set_count"]) else None,
            int(row["duration_minutes"]) if pd.notna(row["duration_minutes"]) else None,
            float(row["distance_km"]) if pd.notna(row["distance_km"]) else None,
        ),
        axis=1,
    )
    return updated


def backfill_workout_calories(log_dir: str) -> list[str]:
    """Recalculate calories for every historical workout CSV, creating .bak files first."""
    log_path = Path(log_dir)
    if not log_path.exists():
        return []

    updated_files: list[str] = []
    for csv_path in sorted(log_path.glob("workouts_*.csv")):
        backup_path = csv_path.with_suffix(csv_path.suffix + ".bak")
        if not backup_path.exists():
            backup_path.write_bytes(csv_path.read_bytes())

        df = pd.read_csv(csv_path)
        normalized = normalize(df, WORKOUT_COLUMNS)
        recalculated = recalculate_workout_calories_frame(normalized)
        out = recalculated.copy()
        for col in out.columns:
            if pd.api.types.is_datetime64_any_dtype(out[col]):
                out[col] = out[col].dt.strftime(TIMESTAMP_FORMAT)
                out[col] = out[col].where(out[col].notna(), other=None)
        out.to_csv(csv_path, index=False)
        updated_files.append(str(csv_path))

    return updated_files


class WorkoutStore:
    """Manages workouts and workout sets with CSV persistence."""

    def __init__(self, log_dir: str, backup_dir: str | None = None):
        self.log_dir = log_dir
        self.backup_dir = backup_dir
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
        save_daily(self.workouts, self.log_dir, "workouts", backup_dir=self.backup_dir)
        save_daily(self.workout_sets, self.log_dir, "workout_sets", backup_dir=self.backup_dir)

    def _sync_workout_done_from_sets(self, workout_id: int):
        """Auto-complete home workouts when all remaining sets are done."""
        workout_idx = self.workouts.index[self.workouts["workout_id"] == workout_id]
        if len(workout_idx) != 1:
            return

        sets = self.workout_sets[self.workout_sets["workout_id"] == workout_id]
        if sets.empty:
            return

        idx = workout_idx[0]
        all_done = bool(sets["done"].all())
        self.workouts.at[idx, "done"] = all_done
        self.workouts.at[idx, "completed_at"] = current_timestamp() if all_done else pd.NaT

    # --- Workout CRUD ---

    def add_workout(
        self,
        workout_type: str,
        exercise: str = "",
        reps: int | None = None,
        set_count: int = 0,
        duration: int | None = None,
        distance_km: float | None = None,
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
                and (
                    (pd.isna(last["repetitions"]) and reps is None)
                    or (pd.notna(last["repetitions"]) and int(last["repetitions"]) == reps)
                )
                and (
                    (pd.isna(last["set_count"]) and set_count == 0)
                    or (pd.notna(last["set_count"]) and int(last["set_count"]) == set_count)
                )
                and (
                    (pd.isna(last["duration_minutes"]) and duration is None)
                    or (pd.notna(last["duration_minutes"]) and int(last["duration_minutes"]) == duration)
                )
                and (
                    (pd.isna(last["distance_km"]) and distance_km is None)
                    or (
                        pd.notna(last["distance_km"])
                        and round(float(last["distance_km"]), 3) == round(float(distance_km), 3)
                    )
                )
                and str(last["notes"] if pd.notna(last["notes"]) else "") == notes.strip()
                and pd.notna(last["created_at"])
                and (datetime.now() - last["created_at"].to_pydatetime()).total_seconds() < 2
            ):
                return None

        new_id = 1 if df.empty else int(df["workout_id"].max()) + 1
        calories = calculate_calories(workout_type, exercise, reps, set_count, duration, distance_km)

        new_row = pd.DataFrame([{
            "workout_id": new_id,
            "workout_type": workout_type,
            "notes": notes.strip(),
            "exercise": exercise,
            "repetitions": reps,
            "set_count": set_count,
            "duration_minutes": duration,
            "distance_km": distance_km,
            "calories": calories,
            "done": False,
            "created_at": current_timestamp(),
            "completed_at": pd.NaT,
        }])

        self.workouts = pd.concat([df, new_row], ignore_index=True)

        # Create individual sets for home workouts
        if (
            workout_type in {"Home workout", "Gym workout"}
            and exercise != "Rowing"
            and set_count > 0
            and reps is not None
        ):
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
        self._sync_workout_done_from_sets(int(ws.at[i, "workout_id"]))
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
        self._sync_workout_done_from_sets(int(wid))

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
