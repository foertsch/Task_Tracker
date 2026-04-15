"""Integration tests for the 3/3/3 daily planner routes."""

from __future__ import annotations

import os
import tempfile
from datetime import date

import pandas as pd
import pytest

from app import create_app
from models.daily_plan import (
    DailyPlanStore,
    SLOT_FOCUS,
    SLOT_MAINTENANCE,
    SLOT_SHORT,
)
from models.tasks import TaskStore


@pytest.fixture
def app():
    with tempfile.TemporaryDirectory() as tmpdir:
        os.environ["FLASK_SECRET_KEY"] = "test-secret"
        application = create_app()
        application.config["LOG_DIR"] = tmpdir
        application.config["TESTING"] = True
        yield application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def log_dir(app):
    return app.config["LOG_DIR"]


@pytest.fixture
def today_iso():
    return date.today().isoformat()


# ── Summary endpoint ────────────────────────────────


class TestSummary:
    def test_empty_renders_prompt(self, client):
        r = client.get("/daily-plan/summary")
        assert r.status_code == 200
        assert b"daily-plan-summary" in r.data
        assert b"dp-summary-empty" in r.data
        assert b"Plan" in r.data

    def test_with_plan_renders_chips(self, client, log_dir, today_iso):
        store = DailyPlanStore(log_dir)
        store.set_plan(date.today(), [
            {"slot_type": SLOT_FOCUS, "slot_index": 0, "text": "Focus thing", "goal": "Draft spec"},
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Call dentist"},
            {"slot_type": SLOT_MAINTENANCE, "slot_index": 0, "text": "Walk 45min"},
        ])
        r = client.get(f"/daily-plan/summary?date={today_iso}")
        assert r.status_code == 200
        assert b"Draft spec" in r.data
        assert b"Call dentist" in r.data
        assert b"Walk 45min" in r.data
        assert b"dp-chip" in r.data


# ── Drawer endpoint ─────────────────────────────────


class TestDrawer:
    def test_default_drawer_renders_three_sections(self, client):
        r = client.get("/daily-plan/drawer")
        assert r.status_code == 200
        assert b"dp-col-focus" in r.data
        assert b"dp-col-short" in r.data
        assert b"dp-col-maintenance" in r.data

    def test_drawer_respects_configured_counts(self, client):
        r = client.get("/daily-plan/drawer?focus_count=1&short_count=2&maintenance_count=1")
        assert r.status_code == 200
        body = r.data.decode()
        # Each slot row contains a data-slot-index attribute, count them per section
        assert body.count('name="focus_0_goal"') == 1
        assert body.count('name="short_0_task_id"') == 1
        assert body.count('name="short_1_task_id"') == 1
        assert body.count('name="short_2_task_id"') == 0  # count=2 clamps
        assert body.count('name="maintenance_0_text"') == 1

    def test_drawer_clamps_wild_counts(self, client):
        # MAX_SLOTS_PER_SECTION = 10
        r = client.get("/daily-plan/drawer?short_count=999")
        assert r.status_code == 200
        body = r.data.decode()
        assert body.count('name="short_9_task_id"') == 1
        assert body.count('name="short_10_task_id"') == 0

    def test_drawer_does_not_auto_prefill(self, client, log_dir):
        """Drawer should NOT auto-populate yesterday — user clicks button."""
        from datetime import timedelta
        yesterday = date.today() - timedelta(days=1)
        DailyPlanStore(log_dir).set_plan(yesterday, [
            {"slot_type": SLOT_MAINTENANCE, "slot_index": 0, "text": "Morning pages"},
        ])
        r = client.get(f"/daily-plan/drawer?date={date.today().isoformat()}")
        assert r.status_code == 200
        assert b"Morning pages" not in r.data

    def test_populate_from_yesterday_fills_empty_slots(self, client, log_dir):
        from datetime import timedelta
        yesterday = date.today() - timedelta(days=1)
        DailyPlanStore(log_dir).set_plan(yesterday, [
            {"slot_type": SLOT_MAINTENANCE, "slot_index": 0, "text": "Morning pages"},
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Call bank"},
        ])
        r = client.post(f"/daily-plan/populate-from-yesterday?date={date.today().isoformat()}")
        assert r.status_code == 200
        assert b"Morning pages" in r.data
        assert b"Call bank" in r.data

    def test_drawer_reflects_existing_plan(self, client, log_dir, today_iso):
        DailyPlanStore(log_dir).set_plan(date.today(), [
            {"slot_type": SLOT_FOCUS, "slot_index": 0, "goal": "Finish draft", "text": "Novel chapter 3"},
        ])
        r = client.get(f"/daily-plan/drawer?date={today_iso}")
        assert r.status_code == 200
        # Existing goal pre-fills the input
        assert b'value="Finish draft"' in r.data


# ── Save endpoint ───────────────────────────────────


class TestSavePlan:
    def test_save_persists_filled_slots(self, client, log_dir, today_iso):
        r = client.post(f"/daily-plan?date={today_iso}", data={
            "focus_0_goal": "Draft spec",
            "focus_0_text": "Spec doc",
            "focus_0_hours": "3",
            "short_0_text": "Call dentist",
            "short_1_text": "Email Alex",
            "maintenance_0_text": "Walk",
        })
        assert r.status_code == 200

        df = DailyPlanStore(log_dir).load(date.today())
        assert len(df) == 4
        assert "Draft spec" in set(df["goal"])
        assert "Call dentist" in set(df["text"])
        assert "Walk" in set(df["text"])

    def test_save_skips_empty_slots(self, client, log_dir, today_iso):
        client.post(f"/daily-plan?date={today_iso}", data={
            "short_0_text": "Just this",
            "short_1_text": "",
            "maintenance_2_text": "   ",
        })
        df = DailyPlanStore(log_dir).load(date.today())
        assert len(df) == 1
        assert df.iloc[0]["text"] == "Just this"

    def test_save_returns_drawer_and_oob_summary(self, client, today_iso):
        r = client.post(f"/daily-plan?date={today_iso}", data={
            "short_0_text": "Task",
        })
        assert r.status_code == 200
        body = r.data
        # Panel inner markup present
        assert b"dp-panel-inner" in body
        # OOB summary present
        assert b'hx-swap-oob="outerHTML"' in body
        assert b"daily-plan-summary" in body

    def test_save_preserves_done_state_of_existing_slot(self, client, log_dir, today_iso):
        store = DailyPlanStore(log_dir)
        store.set_plan(date.today(), [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Original"},
        ])
        store.toggle_slot(date.today(), SLOT_SHORT, 0)

        # Now re-save with edited text for slot 0
        client.post(f"/daily-plan?date={today_iso}", data={
            "short_0_text": "Edited",
        })
        df = store.load(date.today())
        assert df.iloc[0]["text"] == "Edited"
        assert bool(df.iloc[0]["done"]) is True


# ── Toggle endpoint ─────────────────────────────────


class TestToggle:
    def test_toggle_flips_done(self, client, log_dir, today_iso):
        DailyPlanStore(log_dir).set_plan(date.today(), [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Task"},
        ])
        r = client.post(f"/daily-plan/toggle/short/0?date={today_iso}")
        assert r.status_code == 200
        df = DailyPlanStore(log_dir).load(date.today())
        assert bool(df.iloc[0]["done"]) is True

    def test_toggle_unknown_slot_type_returns_400(self, client, today_iso):
        r = client.post(f"/daily-plan/toggle/bogus/0?date={today_iso}")
        assert r.status_code == 400

    def test_toggle_missing_slot_returns_404(self, client, today_iso):
        r = client.post(f"/daily-plan/toggle/short/0?date={today_iso}")
        assert r.status_code == 404

    def test_toggle_cascades_to_linked_task(self, client, log_dir, today_iso):
        task_store = TaskStore(log_dir)
        new_task = task_store.add_task("Linked task", "Work", skip_recent_duplicate_check=True)
        task_id = int(new_task["id"])

        DailyPlanStore(log_dir).set_plan(date.today(), [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Linked", "task_id": task_id},
        ])
        client.post(f"/daily-plan/toggle/short/0?date={today_iso}")

        task_store_refresh = TaskStore(log_dir)
        assert bool(task_store_refresh.get_task(task_id)["done"]) is True

    def test_toggle_cascades_to_linked_subtask(self, client, log_dir, today_iso):
        task_store = TaskStore(log_dir)
        new_task = task_store.add_task("Parent", "Work", skip_recent_duplicate_check=True)
        parent_id = int(new_task["id"])
        sub = task_store.add_subtask(parent_id, "Step 1")
        sub_id = int(sub["sub_id"])

        DailyPlanStore(log_dir).set_plan(date.today(), [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Step 1",
             "task_id": parent_id, "subtask_id": sub_id},
        ])
        client.post(f"/daily-plan/toggle/short/0?date={today_iso}")

        reloaded = TaskStore(log_dir).subtasks
        assert bool(reloaded[reloaded["sub_id"] == sub_id].iloc[0]["done"]) is True

    def test_toggle_uncheck_does_not_uncheck_linked_task(self, client, log_dir, today_iso):
        """Unchecking a slot should NOT re-open a linked task — avoid surprise edits."""
        task_store = TaskStore(log_dir)
        new_task = task_store.add_task("Linked", "Work", skip_recent_duplicate_check=True)
        task_id = int(new_task["id"])

        DailyPlanStore(log_dir).set_plan(date.today(), [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "x", "task_id": task_id},
        ])
        # Check → both become done
        client.post(f"/daily-plan/toggle/short/0?date={today_iso}")
        assert bool(TaskStore(log_dir).get_task(task_id)["done"]) is True

        # Uncheck slot → task stays done
        client.post(f"/daily-plan/toggle/short/0?date={today_iso}")
        assert bool(TaskStore(log_dir).get_task(task_id)["done"]) is True


# ── Orphan-on-subtask-delete integration ───────────


class TestOrphanHook:
    def test_deleting_subtask_orphans_daily_plan_slot(self, client, log_dir, today_iso):
        task_store = TaskStore(log_dir)
        new_task = task_store.add_task("Parent", "Work", skip_recent_duplicate_check=True)
        parent_id = int(new_task["id"])
        sub = task_store.add_subtask(parent_id, "Step A")
        sub_id = int(sub["sub_id"])

        DailyPlanStore(log_dir).set_plan(date.today(), [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Step A",
             "task_id": parent_id, "subtask_id": sub_id},
        ])

        client.delete(f"/subtasks/{sub_id}")

        df = DailyPlanStore(log_dir).load(date.today())
        row = df.iloc[0]
        assert pd.isna(row["subtask_id"])
        # Text preserved as free-text orphan
        assert row["text"] == "Step A"
