"""Tests for the CSV-backed data models."""

import os
from datetime import date, datetime, timedelta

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
from models.tasks import TIME_SENSITIVE, TaskStore
from models.workouts import WorkoutStore, backfill_workout_calories, calculate_calories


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
        assert "due_time" in result.columns
        assert "calendar_event_id" in result.columns
        assert bool(result.at[0, "done"]) is False

    def test_defaults_calendar_sync_state_to_none(self):
        df = pd.DataFrame({
            "id": [1],
            "task": ["Test"],
            "annotation": ["Time Sensitive"],
            "order": [1],
            "done": [False],
            "created_at": ["2025-12-05 10:00"],
            "completed_at": [None],
        })
        result = normalize(df, TASK_COLUMNS)
        assert result.at[0, "calendar_sync_state"] == "none"

    def test_normalize_preserves_blank_string_fields(self):
        df = pd.DataFrame({
            "id": [1],
            "task": ["Test"],
            "annotation": ["Time Sensitive"],
            "order": [1],
            "done": [False],
            "due_date": [None],
            "due_time": [None],
            "recurrence": [None],
            "calendar_id": [None],
            "calendar_name": [None],
            "calendar_event_id": [None],
            "calendar_sync_state": [None],
            "calendar_last_error": [None],
            "last_synced_at": [None],
            "created_at": ["2025-12-05 10:00"],
            "completed_at": [None],
        })
        result = normalize(df, TASK_COLUMNS)
        assert result.at[0, "due_date"] == ""
        assert result.at[0, "due_time"] == ""
        assert result.at[0, "calendar_id"] == ""
        assert result.at[0, "calendar_name"] == ""
        assert result.at[0, "calendar_event_id"] == ""
        assert result.at[0, "calendar_last_error"] == ""
        assert result.at[0, "calendar_sync_state"] == "none"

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
        assert "distance_km" in df.columns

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

    def test_save_daily_mirrors_to_backup_dir(self, tmp_log_dir):
        backup_dir = os.path.join(tmp_log_dir, "backup")
        df = pd.DataFrame([{
            "id": 1,
            "task": "Back me up",
            "annotation": "Personal",
            "order": 1,
            "done": False,
            "created_at": datetime(2025, 12, 5, 10, 0),
            "completed_at": pd.NaT,
        }])
        df = normalize(df, TASK_COLUMNS)

        save_daily(df, tmp_log_dir, "tasks", backup_dir=backup_dir)

        backup_file = daily_path(backup_dir, "tasks")
        assert os.path.exists(backup_file)
        backup_versions = load_schema_versions(backup_dir)
        assert backup_versions["tasks"] == SCHEMA_VERSIONS["tasks"]

    def test_save_daily_still_succeeds_when_backup_write_fails(self, tmp_log_dir, monkeypatch):
        df = normalize(None, TASK_COLUMNS)

        from models import csv_store

        original = csv_store._write_daily_dataset
        calls = []

        def fake_write(frame, path, prefix):
            calls.append(path)
            if "backup" in path:
                raise OSError("disk full")
            return original(frame, path, prefix)

        monkeypatch.setattr(csv_store, "_write_daily_dataset", fake_write)

        save_daily(df, tmp_log_dir, "tasks", backup_dir=os.path.join(tmp_log_dir, "backup"))

        assert os.path.exists(daily_path(tmp_log_dir, "tasks"))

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
        assert result["due_time"] == ""
        assert result["calendar_event_id"] == ""
        assert result["calendar_sync_state"] == "none"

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

    def test_archive_task_hides_from_views(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Keep", "Personal")
        store.add_task("Archive me", "Work")
        task_id = int(store.tasks[store.tasks["task"] == "Archive me"]["id"].iloc[0])

        assert store.archive_task(task_id) is True
        assert bool(store.tasks[store.tasks["id"] == task_id].iloc[0]["archived"]) is True
        assert "Archive me" not in store.get_undone()["task"].tolist()

    def test_archive_task_keeps_row_in_csv(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Archive me", "Personal")
        task_id = int(store.tasks.at[0, "id"])
        store.archive_task(task_id)

        reloaded = TaskStore(tmp_log_dir)
        assert len(reloaded.tasks) == 1
        assert bool(reloaded.tasks.at[0, "archived"]) is True

    def test_archive_task_nonexistent_returns_false(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        assert store.archive_task(999) is False

    def test_archived_task_excluded_from_get_created_today(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Keep", "Personal")
        store.add_task("Gone", "Work")
        task_id = int(store.tasks[store.tasks["task"] == "Gone"]["id"].iloc[0])
        store.archive_task(task_id)

        assert "Gone" not in store.get_created_today()["task"].tolist()

    def test_archived_time_sensitive_excluded_from_calendar(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Hidden", TIME_SENSITIVE, due_date=date.today().isoformat())
        task_id = int(store.tasks.at[0, "id"])
        store.archive_task(task_id)

        assert store.get_time_sensitive_undone().empty
        assert store.get_tasks_for_date(date.today()).empty

    def test_archived_parent_hides_subtask_from_shortlist(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        parent = store.add_task("Parent", "Personal")
        task_id = int(parent["id"])
        store.add_subtask(task_id, "Sub")
        sub_id = int(store.subtasks.at[0, "sub_id"])
        store.shortlist_subtask(sub_id)

        store.archive_task(task_id)

        assert store.get_shortlisted_subtasks().empty

    def test_update_calendar_sync(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Tax appointment", TIME_SENSITIVE, due_date="2026-03-24", due_time="09:00")
        task_id = int(store.tasks.at[0, "id"])

        updated = store.update_calendar_sync(
            task_id,
            calendar_id="Task Tracker",
            calendar_name="Task Tracker",
            calendar_event_id="event-123",
            calendar_sync_state="synced",
            calendar_last_error="",
        )

        assert updated is True
        assert store.tasks.at[0, "calendar_event_id"] == "event-123"
        assert store.tasks.at[0, "calendar_sync_state"] == "synced"
        assert pd.notna(store.tasks.at[0, "last_synced_at"])

    def test_mark_calendar_sync_error_preserves_existing_link(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Tax appointment", TIME_SENSITIVE, due_date="2026-03-24", due_time="09:00")
        task_id = int(store.tasks.at[0, "id"])
        store.update_calendar_sync(
            task_id,
            calendar_id="Task Tracker",
            calendar_name="Task Tracker",
            calendar_event_id="event-123",
            calendar_sync_state="synced",
            calendar_last_error="",
        )

        marked = store.mark_calendar_sync_error(task_id, "Calendar permission denied")

        assert marked is True
        assert store.tasks.at[0, "calendar_event_id"] == "event-123"
        assert store.tasks.at[0, "calendar_sync_state"] == "error"
        assert store.tasks.at[0, "calendar_last_error"] == "Calendar permission denied"

    def test_toggle_recurring_synced_task_spawns_next_instance_without_old_event_link(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task(
            "Weekly review",
            TIME_SENSITIVE,
            due_date="2026-03-24",
            due_time="09:00",
            recurrence="weekly",
        )
        task_id = int(store.tasks.at[0, "id"])
        store.update_calendar_sync(
            task_id,
            calendar_id="Task Tracker",
            calendar_name="Task Tracker",
            calendar_event_id="event-123",
            calendar_sync_state="synced",
            calendar_last_error="",
        )

        store.toggle_task(task_id)

        assert len(store.tasks) == 2
        next_task = store.tasks[store.tasks["done"] == False].iloc[0]
        assert next_task["due_date"] == "2026-03-31"
        assert next_task["calendar_name"] == "Task Tracker"
        assert next_task["calendar_id"] == "Task Tracker"
        assert next_task["calendar_event_id"] == ""
        assert next_task["calendar_sync_state"] == "none"
        assert next_task["calendar_last_error"] == ""
        assert pd.isna(next_task["last_synced_at"])

    def test_update_time_sensitive_schedule(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Prepare slides", TIME_SENSITIVE, due_date="2026-03-24", due_time="09:00")

        updated = store.update_time_sensitive_schedule(1, due_date="2026-03-25", due_time="14:30")

        assert updated is True
        assert store.tasks.at[0, "due_date"] == "2026-03-25"
        assert store.tasks.at[0, "due_time"] == "14:30"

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
# Time Sensitive tasks
# ──────────────────────────────────────────


class TestTimeSensitive:
    def test_add_time_sensitive_task(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)

        result = store.add_task(
            "Renew passport",
            TIME_SENSITIVE,
            due_date="2026-03-24",
            due_time="09:30",
            recurrence="weekly",
        )

        assert result is not None
        assert result["annotation"] == TIME_SENSITIVE
        assert result["due_date"] == "2026-03-24"
        assert result["due_time"] == "09:30"
        assert result["recurrence"] == "weekly"
        assert result["calendar_id"] == ""
        assert result["calendar_name"] == ""
        assert result["calendar_event_id"] == ""
        assert result["calendar_sync_state"] == "none"
        assert result["calendar_last_error"] == ""
        assert pd.isna(result["last_synced_at"])

    def test_get_undone_excludes_time_sensitive(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Desk task", "Personal")
        store.add_task("Due task", TIME_SENSITIVE, due_date="2026-03-24")

        undone = store.get_undone()

        assert undone["task"].tolist() == ["Desk task"]

    def test_get_time_sensitive_undone_returns_sorted_tasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Later", TIME_SENSITIVE, due_date="2026-03-25")
        store.add_task("Sooner", TIME_SENSITIVE, due_date="2026-03-24")

        tasks = store.get_time_sensitive_undone()

        assert tasks["task"].tolist() == ["Sooner", "Later"]

    def test_get_tasks_for_date_returns_matching_due_date(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        target = date.today()
        store.add_task("Today", TIME_SENSITIVE, due_date=target.isoformat())
        store.add_task("Tomorrow", TIME_SENSITIVE, due_date=(target + timedelta(days=1)).isoformat())

        tasks = store.get_tasks_for_date(target)

        assert tasks["task"].tolist() == ["Today"]

    def test_get_tasks_for_date_projects_daily_recurring_tasks_forward(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        today = date.today()
        target = today + timedelta(days=3)
        store.add_task("Daily check-in", TIME_SENSITIVE, due_date=today.isoformat(), recurrence="daily")

        tasks = store.get_tasks_for_date(target)

        assert tasks["task"].tolist() == ["Daily check-in"]

    def test_get_tasks_for_date_projects_every_two_days_forward(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        today = date.today()
        store.add_task(
            "Alternate-day habit",
            TIME_SENSITIVE,
            due_date=today.isoformat(),
            recurrence="every_two_days",
        )

        matching = store.get_tasks_for_date(today + timedelta(days=4))
        non_matching = store.get_tasks_for_date(today + timedelta(days=3))

        assert matching["task"].tolist() == ["Alternate-day habit"]
        assert non_matching.empty

    def test_get_tasks_for_date_projects_biweekly_forward(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        today = date.today()
        store.add_task("Biweekly review", TIME_SENSITIVE, due_date=today.isoformat(), recurrence="biweekly")

        matching = store.get_tasks_for_date(today + timedelta(days=14))
        non_matching = store.get_tasks_for_date(today + timedelta(days=7))

        assert matching["task"].tolist() == ["Biweekly review"]
        assert non_matching.empty

    def test_get_calendar_data_counts_tasks_per_day(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        today = date.today()
        tomorrow = today + timedelta(days=1)
        store.add_task("A", TIME_SENSITIVE, due_date=today.isoformat())
        store.add_task("B", TIME_SENSITIVE, due_date=today.isoformat())
        store.add_task("C", TIME_SENSITIVE, due_date=tomorrow.isoformat())

        calendar = store.get_calendar_data(num_days=3)

        assert len(calendar) == 3
        assert calendar[0]["task_count"] == 2
        assert calendar[0]["is_today"] is True
        assert calendar[1]["task_count"] == 1

    def test_get_calendar_data_counts_projected_recurring_tasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        today = date.today()
        store.add_task("Daily", TIME_SENSITIVE, due_date=today.isoformat(), recurrence="daily")
        store.add_task("Every two", TIME_SENSITIVE, due_date=today.isoformat(), recurrence="every_two_days")

        calendar = store.get_calendar_data(num_days=4)

        assert [entry["task_count"] for entry in calendar] == [2, 1, 2, 1]

    def test_get_due_soon_time_sensitive_tasks_includes_today_and_tomorrow(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        today = date.today()
        store.add_task("Today task", TIME_SENSITIVE, due_date=today.isoformat())
        store.add_task("Tomorrow task", TIME_SENSITIVE, due_date=(today + timedelta(days=1)).isoformat())
        store.add_task("Later task", TIME_SENSITIVE, due_date=(today + timedelta(days=3)).isoformat())

        due_soon = store.get_due_soon_time_sensitive_tasks()

        assert due_soon["task"].tolist() == ["Today task", "Tomorrow task"]

    def test_auto_shortlist_due_today(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        parent = store.add_task("Today task", TIME_SENSITIVE, due_date=date.today().isoformat())
        store.add_subtask(int(parent["id"]), "Prepare docs")

        reloaded = TaskStore(tmp_log_dir)
        shortlisted = reloaded.get_shortlisted_subtasks()

        assert shortlisted["title"].tolist() == ["Prepare docs"]

    def test_auto_shortlist_skips_future_tasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        future_date = (date.today() + timedelta(days=3)).isoformat()
        parent = store.add_task("Future task", TIME_SENSITIVE, due_date=future_date)
        store.add_subtask(int(parent["id"]), "Not urgent yet")

        reloaded = TaskStore(tmp_log_dir)

        assert reloaded.get_shortlisted_subtasks().empty

    def test_auto_shortlist_due_tomorrow(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        tomorrow = date.today() + timedelta(days=1)
        parent = store.add_task("Tomorrow task", TIME_SENSITIVE, due_date=tomorrow.isoformat())
        store.add_subtask(int(parent["id"]), "Prep materials")

        reloaded = TaskStore(tmp_log_dir)
        shortlisted = reloaded.get_shortlisted_subtasks()

        assert shortlisted["title"].tolist() == ["Prep materials"]

    def test_auto_shortlist_skips_completed_parent_tasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        parent = store.add_task("Done task", TIME_SENSITIVE, due_date=date.today().isoformat())
        task_id = int(parent["id"])
        store.add_subtask(task_id, "Should not shortlist")
        store.toggle_task(task_id)

        reloaded = TaskStore(tmp_log_dir)
        assert reloaded.get_shortlisted_subtasks().empty

    def test_auto_shortlist_skips_non_time_sensitive_tasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        parent = store.add_task("Regular task", "Personal")
        store.add_subtask(int(parent["id"]), "Regular subtask")

        reloaded = TaskStore(tmp_log_dir)
        assert reloaded.get_shortlisted_subtasks().empty

    def test_auto_shortlist_is_idempotent_for_existing_shortlisted_subtasks(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        parent = store.add_task("Today task", TIME_SENSITIVE, due_date=date.today().isoformat())
        store.add_subtask(int(parent["id"]), "Prepare docs")
        sub_id = int(store.subtasks.at[0, "sub_id"])
        store.shortlist_subtask(sub_id)
        first_added_at = store.subtasks.at[0, "shortlist_added_at"]

        reloaded = TaskStore(tmp_log_dir)
        shortlisted = reloaded.get_shortlisted_subtasks()

        assert len(shortlisted) == 1
        assert reloaded.subtasks.at[0, "shortlist_added_at"] == first_added_at

    def test_toggle_task_spawns_next_daily_occurrence(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Daily check-in", TIME_SENSITIVE, due_date="2026-03-24", recurrence="daily")

        store.toggle_task(1)

        assert len(store.tasks) == 2
        next_task = store.tasks.sort_values("id").iloc[-1]
        assert next_task["task"] == "Daily check-in"
        assert next_task["due_date"] == "2026-03-25"
        assert bool(next_task["done"]) is False

    def test_toggle_task_spawns_next_every_two_days_occurrence(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task(
            "Alternate-day habit",
            TIME_SENSITIVE,
            due_date="2026-03-24",
            recurrence="every_two_days",
        )

        store.toggle_task(1)

        next_task = store.tasks.sort_values("id").iloc[-1]
        assert next_task["due_date"] == "2026-03-26"

    def test_toggle_task_spawns_next_biweekly_occurrence(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Biweekly review", TIME_SENSITIVE, due_date="2026-03-24", recurrence="biweekly")

        store.toggle_task(1)

        next_task = store.tasks.sort_values("id").iloc[-1]
        assert next_task["due_date"] == "2026-04-07"

    def test_toggle_task_with_no_recurrence_does_not_spawn_copy(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("One-off", TIME_SENSITIVE, due_date="2026-03-24", recurrence="none")

        store.toggle_task(1)

        assert len(store.tasks) == 1

    def test_toggle_task_back_to_undone_does_not_spawn_duplicate(self, tmp_log_dir):
        store = TaskStore(tmp_log_dir)
        store.add_task("Weekly check-in", TIME_SENSITIVE, due_date="2026-03-24", recurrence="weekly")

        store.toggle_task(1)
        store.toggle_task(1)

        assert len(store.tasks) == 2


# ──────────────────────────────────────────
# calculate_calories
# ──────────────────────────────────────────


class TestCalculateCalories:
    def test_pushups(self):
        assert calculate_calories("Home workout", "Pushups", 10, 3) == 19.7

    def test_situps(self):
        assert calculate_calories("Home workout", "Situps", 10, 3) == 19.7

    def test_calf_raises(self):
        assert calculate_calories("Home workout", "Calf raises", 10, 3) == 5.2

    def test_biceps_curl(self):
        assert calculate_calories("Home workout", "Biceps curl", 10, 3) == 9.2

    def test_squats(self):
        assert calculate_calories("Home workout", "Squats", 10, 3) == 17.5

    def test_unknown_exercise(self):
        assert calculate_calories("Home workout", "Burpees", 10, 3) == 7.9

    def test_basketball(self):
        assert calculate_calories("Basketball", duration=30) == 393.8

    def test_gym_pull_ups(self):
        assert calculate_calories("Gym workout", "Pull ups", 10, 3) == 19.7

    def test_gym_rowing(self):
        assert calculate_calories("Gym workout", "Rowing", distance_km=2.5) == 159.7

    def test_missing_data(self):
        assert calculate_calories("Home workout") is None
        assert calculate_calories("Basketball") is None
        assert calculate_calories("Gym workout", "Rowing") is None


# ──────────────────────────────────────────
# WorkoutStore
# ──────────────────────────────────────────


class TestWorkoutStore:
    def test_add_home_workout(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        result = store.add_workout("Home workout", "Pushups", 10, 3)
        assert result is not None
        assert result["calories"] == 19.7
        assert len(store.workout_sets) == 3  # 3 sets created

    def test_add_basketball(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        result = store.add_workout("Basketball", duration=30, notes="pickup game")
        assert result is not None
        assert result["calories"] == 393.8
        assert len(store.workout_sets) == 0  # no sets for basketball

    def test_add_gym_pull_ups_creates_sets(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        result = store.add_workout("Gym workout", "Pull ups", 8, 3)

        assert result is not None
        assert result["calories"] == 15.8
        assert len(store.workout_sets) == 3

    def test_add_gym_rowing_uses_distance(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        result = store.add_workout("Gym workout", "Rowing", distance_km=2.0, notes="steady pace")

        assert result is not None
        assert result["calories"] == 127.8
        assert result["distance_km"] == 2.0
        assert len(store.workout_sets) == 0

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
        assert bool(store.workouts.at[0, "done"]) is False

    def test_all_sets_done_auto_completes_home_workout(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 2)

        first_set_id = int(store.workout_sets.at[0, "set_id"])
        second_set_id = int(store.workout_sets.at[1, "set_id"])

        store.toggle_workout_set(first_set_id)
        assert bool(store.workouts.at[0, "done"]) is False

        store.toggle_workout_set(second_set_id)
        assert bool(store.workouts.at[0, "done"]) is True
        assert pd.notna(store.workouts.at[0, "completed_at"])

    def test_unchecking_a_set_reopens_home_workout(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 2)

        first_set_id = int(store.workout_sets.at[0, "set_id"])
        second_set_id = int(store.workout_sets.at[1, "set_id"])

        store.toggle_workout_set(first_set_id)
        store.toggle_workout_set(second_set_id)
        assert bool(store.workouts.at[0, "done"]) is True

        store.toggle_workout_set(first_set_id)
        assert bool(store.workouts.at[0, "done"]) is False
        assert pd.isna(store.workouts.at[0, "completed_at"])

    def test_delete_workout_set_decrements_count(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 3)
        set_id = int(store.workout_sets.at[0, "set_id"])

        assert int(store.workouts.at[0, "set_count"]) == 3
        store.delete_workout_set(set_id)
        assert int(store.workouts.at[0, "set_count"]) == 2
        assert len(store.workout_sets) == 2

    def test_delete_workout_set_recomputes_parent_done_state(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        store.add_workout("Home workout", "Pushups", 10, 2)
        first_set_id = int(store.workout_sets.at[0, "set_id"])
        second_set_id = int(store.workout_sets.at[1, "set_id"])

        store.toggle_workout_set(first_set_id)
        store.toggle_workout_set(second_set_id)
        assert bool(store.workouts.at[0, "done"]) is True

        store.delete_workout_set(second_set_id)
        assert int(store.workouts.at[0, "set_count"]) == 1
        assert bool(store.workouts.at[0, "done"]) is True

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

    def test_add_home_workout_allows_quick_second_entry_when_details_change(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        first = store.add_workout("Home workout", "Pushups", 10, 3)
        second = store.add_workout("Home workout", "Pushups", 12, 3)

        assert first is not None
        assert second is not None
        assert len(store.workouts) == 2
        assert len(store.workout_sets) == 6

    def test_add_home_workout_blocks_immediate_exact_duplicate(self, tmp_log_dir):
        store = WorkoutStore(tmp_log_dir)
        first = store.add_workout("Home workout", "Pushups", 10, 3, notes="morning")
        second = store.add_workout("Home workout", "Pushups", 10, 3, notes="morning")

        assert first is not None
        assert second is None
        assert len(store.workouts) == 1

    def test_backfill_workout_calories_updates_existing_logs_and_creates_backup(self, tmp_log_dir):
        df = pd.DataFrame(
            [
                {
                    "workout_id": 1,
                    "workout_type": "Home workout",
                    "notes": "",
                    "exercise": "Pushups",
                    "repetitions": 10,
                    "set_count": 3,
                    "duration_minutes": pd.NA,
                    "distance_km": pd.NA,
                    "calories": 9.0,
                    "done": False,
                    "created_at": datetime(2026, 3, 24, 9, 0),
                    "completed_at": pd.NaT,
                }
            ]
        )
        df = normalize(df, WORKOUT_COLUMNS)
        save_daily(df, tmp_log_dir, "workouts")

        updated_files = backfill_workout_calories(tmp_log_dir)

        assert len(updated_files) == 1
        workout_path = daily_path(tmp_log_dir, "workouts")
        assert os.path.exists(workout_path + ".bak")
        updated = load_latest(tmp_log_dir, "workouts", WORKOUT_COLUMNS)
        assert updated.at[0, "calories"] == 19.7
