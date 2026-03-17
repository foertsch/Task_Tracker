"""Tests for the CSV-backed data models."""

import os
from datetime import date, datetime

import pandas as pd
import pytest

from models.csv_store import (
    SUBTASK_COLUMNS,
    SCHEMA_VERSIONS,
    TASK_COLUMNS,
    WORKOUT_COLUMNS,
    WORKOUT_SET_COLUMNS,
    daily_path,
    load_latest,
    load_schema_versions,
    normalize,
    save_daily,
)
from models.tasks import TaskStore
from models.workouts import WorkoutStore, calculate_calories


# ──────────────────────────────────────────
# csv_store: normalize
# ──────────────────────────────────────────


class TestNormalize:
    def test_none_returns_empty_df(self):
        df = normalize(None, TASK_COLUMNS)
        assert df.empty
        assert list(df.columns) == list(TASK_COLUMNS.keys())

    def test_empty_df_returns_empty(self):
        df = normalize(pd.DataFrame(), TASK_COLUMNS)
        assert df.empty

    def test_adds_missing_columns(self):
        df = pd.DataFrame({"id": [1], "task": ["Test"]})
        result = normalize(df, TASK_COLUMNS)
        assert "annotation" in result.columns
        assert "done" in result.columns
        assert bool(result.at[0, "done"]) is False

    def test_coerces_boolean_from_string(self):
        df = pd.DataFrame({
            "id": [1],
            "task": ["Test"],
            "annotation": ["Work"],
            "order": [1],
            "done": ["TRUE"],
            "created_at": ["2025-12-05 10:00"],
            "completed_at": [None],
        })
        result = normalize(df, TASK_COLUMNS)
        assert bool(result.at[0, "done"]) is True

    def test_coerces_boolean_false(self):
        df = pd.DataFrame({
            "id": [1],
            "task": ["Test"],
            "annotation": ["Work"],
            "order": [1],
            "done": ["FALSE"],
            "created_at": ["2025-12-05 10:00"],
            "completed_at": [None],
        })
        result = normalize(df, TASK_COLUMNS)
        assert bool(result.at[0, "done"]) is False

    def test_datetime_parsing(self):
        df = pd.DataFrame({
            "id": [1],
            "task": ["Test"],
            "annotation": ["Work"],
            "order": [1],
            "done": [False],
            "created_at": ["2025-12-05 10:00"],
            "completed_at": [None],
        })
        result = normalize(df, TASK_COLUMNS)
        assert result.at[0, "created_at"].hour == 10
        assert pd.isna(result.at[0, "completed_at"])
        assert str(result["created_at"].dtype) == "datetime64[ns]"

    def test_datetime_precision_is_normalized_to_ns(self):
        df = pd.DataFrame({
            "id": [1],
            "task": ["Test"],
            "annotation": ["Work"],
            "order": [1],
            "done": [False],
            "created_at": pd.Series(["2025-12-05 10:00"], dtype="datetime64[s]"),
            "completed_at": pd.Series([None], dtype="datetime64[s]"),
        })
        result = normalize(df, TASK_COLUMNS)
        assert str(result["created_at"].dtype) == "datetime64[ns]"
        assert str(result["completed_at"].dtype) == "datetime64[ns]"

    def test_subtask_schema(self):
        df = normalize(None, SUBTASK_COLUMNS)
        assert list(df.columns) == list(SUBTASK_COLUMNS.keys())

    def test_workout_schema(self):
        df = normalize(None, WORKOUT_COLUMNS)
        assert list(df.columns) == list(WORKOUT_COLUMNS.keys())

    def test_workout_set_schema(self):
        df = normalize(None, WORKOUT_SET_COLUMNS)
        assert list(df.columns) == list(WORKOUT_SET_COLUMNS.keys())


# ──────────────────────────────────────────
# csv_store: load / save round-trip
# ──────────────────────────────────────────


class TestLoadSave:
    def test_load_empty_dir(self, tmp_log_dir):
        df = load_latest(tmp_log_dir, "tasks", TASK_COLUMNS)
        assert df.empty
        assert list(df.columns) == list(TASK_COLUMNS.keys())

    def test_save_and_load(self, tmp_log_dir):
        df = pd.DataFrame([{
            "id": 1,
            "task": "Test task",
            "annotation": "Personal",
            "order": 1,
            "done": False,
            "created_at": datetime(2025, 12, 5, 10, 0),
            "completed_at": pd.NaT,
        }])
        df = normalize(df, TASK_COLUMNS)

        save_daily(df, tmp_log_dir, "tasks")
        loaded = load_latest(tmp_log_dir, "tasks", TASK_COLUMNS)

        assert len(loaded) == 1
        assert loaded.at[0, "task"] == "Test task"
        assert bool(loaded.at[0, "done"]) is False

    def test_daily_path(self, tmp_log_dir):
        path = daily_path(tmp_log_dir, "tasks", date(2025, 12, 5))
        assert path.endswith("tasks_2025-12-05.csv")

    def test_load_from_sample_csv(self, sample_tasks_csv):
        df = load_latest(sample_tasks_csv, "tasks", TASK_COLUMNS)
        assert len(df) == 3
        assert bool(df.at[1, "done"]) is True

    def test_save_records_schema_version(self, tmp_log_dir):
        df = normalize(None, TASK_COLUMNS)
        save_daily(df, tmp_log_dir, "tasks")
        versions = load_schema_versions(tmp_log_dir)
        assert versions["tasks"] == SCHEMA_VERSIONS["tasks"]

    def test_load_records_schema_version(self, sample_subtasks_csv):
        load_latest(sample_subtasks_csv, "subtasks", SUBTASK_COLUMNS)
        versions = load_schema_versions(sample_subtasks_csv)
        assert versions["subtasks"] == SCHEMA_VERSIONS["subtasks"]


# ──────────────────────────────────────────
# TaskStore
# ──────────────────────────────────────────


class TestTaskStore:
    def test_add_task(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        result = store.add_task("Buy milk", "Personal")
        assert result is not None
        assert result["task"] == "Buy milk"
        assert len(store.tasks) == 1

    def test_add_task_empty_text(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        assert store.add_task("", "Personal") is None
        assert store.add_task("  ", "Personal") is None

    def test_toggle_task(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Test", "Work")
        task_id = int(store.tasks.at[0, "id"])

        new_done = store.toggle_task(task_id)
        assert new_done is True
        assert bool(store.tasks.at[0, "done"]) is True
        assert pd.notna(store.tasks.at[0, "completed_at"])

        # Toggle back
        new_done = store.toggle_task(task_id)
        assert new_done is False
        assert pd.isna(store.tasks.at[0, "completed_at"])

    def test_delete_task(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Task 1", "Personal")
        store.add_task("Task 2", "Work")
        task_id = int(store.tasks.at[0, "id"])

        assert store.delete_task(task_id)
        assert len(store.tasks) == 1
        assert store.tasks.at[0, "task"] == "Task 2"

    def test_delete_task_removes_subtasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Parent", "Personal")
        task_id = int(store.tasks.at[0, "id"])
        store.add_subtask(task_id, "Child 1")
        store.add_subtask(task_id, "Child 2")

        assert len(store.subtasks) == 2
        store.delete_task(task_id)
        assert len(store.subtasks) == 0

    def test_delete_nonexistent(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        assert store.delete_task(999) is False

    def test_reorder_tasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("A", "Personal")
        store.add_task("B", "Personal")
        store.add_task("C", "Personal")

        ids = store.tasks["id"].tolist()
        store.reorder_tasks("Personal", [ids[2], ids[0], ids[1]])

        df = store.tasks
        assert int(df[df["id"] == ids[2]]["order"].iloc[0]) == 1
        assert int(df[df["id"] == ids[0]]["order"].iloc[0]) == 2
        assert int(df[df["id"] == ids[1]]["order"].iloc[0]) == 3

    def test_persistence(self, tmp_log_dir):
        store1 = TaskStore(tmp_log_dir)
        store1.add_task("Persist me", "Official")

        # Load from fresh store
        store2 = TaskStore(tmp_log_dir)
        assert len(store2.tasks) == 1
        assert store2.tasks.at[0, "task"] == "Persist me"

    def test_load_legacy_csv_without_order(self, sample_tasks_csv):
        store = TaskStore(sample_tasks_csv)
        assert len(store.tasks) == 3
        # Order should be assigned
        assert store.tasks["order"].notna().all()


# ──────────────────────────────────────────
# Subtasks
# ──────────────────────────────────────────


class TestSubtasks:
    def test_add_subtask(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Parent", "Personal")
        task_id = int(store.tasks.at[0, "id"])

        result = store.add_subtask(task_id, "Sub item")
        assert result is not None
        assert result["title"] == "Sub item"
        assert result["parent_id"] == task_id

    def test_toggle_subtask(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Parent", "Personal")
        task_id = int(store.tasks.at[0, "id"])
        store.add_subtask(task_id, "Sub")
        sub_id = int(store.subtasks.at[0, "sub_id"])

        assert store.toggle_subtask(sub_id) is True
        assert bool(store.subtasks.at[0, "done"]) is True

    def test_delete_subtask(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Parent", "Personal")
        task_id = int(store.tasks.at[0, "id"])
        store.add_subtask(task_id, "Sub 1")
        store.add_subtask(task_id, "Sub 2")
        sub_id = int(store.subtasks.at[0, "sub_id"])

        assert store.delete_subtask(sub_id)
        assert len(store.subtasks) == 1

    def test_get_subtasks_for(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Task 1", "Personal")
        store.add_task("Task 2", "Work")
        id1 = int(store.tasks.at[0, "id"])
        id2 = int(store.tasks.at[1, "id"])

        store.add_subtask(id1, "Sub A")
        store.add_subtask(id1, "Sub B")
        store.add_subtask(id2, "Sub C")

        subs = store.get_subtasks_for(id1)
        assert len(subs) == 2

    def test_shortlist_subtask(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Parent", "Personal")
        task_id = int(store.tasks.at[0, "id"])
        store.add_subtask(task_id, "Sub")
        sub_id = int(store.subtasks.at[0, "sub_id"])

        assert store.shortlist_subtask(sub_id) is True
        assert bool(store.subtasks.at[0, "shortlisted"]) is True
        assert pd.notna(store.subtasks.at[0, "shortlist_added_at"])

    def test_unshortlist_subtask(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Parent", "Personal")
        task_id = int(store.tasks.at[0, "id"])
        store.add_subtask(task_id, "Sub")
        sub_id = int(store.subtasks.at[0, "sub_id"])

        store.shortlist_subtask(sub_id)
        assert store.unshortlist_subtask(sub_id) is True
        assert bool(store.subtasks.at[0, "shortlisted"]) is False
        assert pd.isna(store.subtasks.at[0, "shortlist_added_at"])

    def test_get_shortlisted_subtasks_excludes_done_items(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Parent", "Personal")
        task_id = int(store.tasks.at[0, "id"])
        store.add_subtask(task_id, "Sub")
        sub_id = int(store.subtasks.at[0, "sub_id"])

        store.shortlist_subtask(sub_id)
        store.toggle_subtask(sub_id)
        shortlisted = store.get_shortlisted_subtasks()
        assert shortlisted.empty

    def test_cannot_shortlist_shopping_subtask(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Groceries", "Shopping list")
        task_id = int(store.tasks.at[0, "id"])
        store.add_subtask(task_id, "Milk")
        sub_id = int(store.subtasks.at[0, "sub_id"])

        assert store.shortlist_subtask(sub_id) is False
        assert store.get_shortlisted_subtasks().empty


# ──────────────────────────────────────────
# calculate_calories
# ──────────────────────────────────────────


class TestCalculateCalories:
    def test_pushups(self):
        assert calculate_calories("Home workout", "Pushups", 10, 3) == 9.0

    def test_situps(self):
        assert calculate_calories("Home workout", "Situps", 10, 3) == 7.5

    def test_calf_raises(self):
        assert calculate_calories("Home workout", "Calf raises", 10, 3) == 3.3

    def test_biceps_curl(self):
        assert calculate_calories("Home workout", "Biceps curl", 10, 3) == 3.9

    def test_squats(self):
        assert calculate_calories("Home workout", "Squats", 10, 3) == 6.0

    def test_unknown_exercise(self):
        assert calculate_calories("Home workout", "Burpees", 10, 3) == 4.5

    def test_basketball(self):
        assert calculate_calories("Basketball", duration=30) == 300.0

    def test_gym(self):
        assert calculate_calories("Gym workout", duration=45) == 450.0

    def test_missing_data(self):
        assert calculate_calories("Home workout") is None
        assert calculate_calories("Basketball") is None


# ──────────────────────────────────────────
# WorkoutStore
# ──────────────────────────────────────────


class TestWorkoutStore:
    def test_add_home_workout(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        result = store.add_workout("Home workout", "Pushups", 10, 3)
        assert result is not None
        assert result["calories"] == 9.0
        assert len(store.workout_sets) == 3  # 3 sets created

    def test_add_basketball(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        result = store.add_workout("Basketball", duration=30, notes="pickup game")
        assert result is not None
        assert result["calories"] == 300.0
        assert len(store.workout_sets) == 0  # no sets for basketball

    def test_toggle_workout(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Basketball", duration=30)
        wid = int(store.workouts.at[0, "workout_id"])

        assert store.toggle_workout(wid) is True
        assert bool(store.workouts.at[0, "done"]) is True

    def test_delete_workout_and_sets(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 3)
        wid = int(store.workouts.at[0, "workout_id"])

        assert len(store.workout_sets) == 3
        assert store.delete_workout(wid)
        assert len(store.workouts) == 0
        assert len(store.workout_sets) == 0

    def test_toggle_workout_set(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 3)
        set_id = int(store.workout_sets.at[0, "set_id"])

        assert store.toggle_workout_set(set_id) is True
        assert bool(store.workout_sets.at[0, "done"]) is True

    def test_delete_workout_set_decrements_count(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 3)
        set_id = int(store.workout_sets.at[0, "set_id"])

        assert int(store.workouts.at[0, "set_count"]) == 3
        store.delete_workout_set(set_id)
        assert int(store.workouts.at[0, "set_count"]) == 2
        assert len(store.workout_sets) == 2

    def test_persistence(self, tmp_log_dir):
        store1 = WorkoutStore(tmp_log_dir)
        store1.add_workout("Basketball", duration=45)

        store2 = WorkoutStore(tmp_log_dir)
        assert len(store2.workouts) == 1
        assert store2.workouts.at[0, "workout_type"] == "Basketball"

    def test_get_sets_for(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 3)
        store.add_workout("Home workout", "Situps", 15, 2)
        wid = int(store.workouts.at[0, "workout_id"])

        sets = store.get_sets_for(wid)
        assert len(sets) == 3
