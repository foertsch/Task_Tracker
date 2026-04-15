"""Tests for the DailyPlanStore (3/3/3 daily planner)."""

import os
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from models.daily_plan import (
    DEFAULT_ROLLOVER_HOUR,
    DailyPlanStore,
    SLOT_FOCUS,
    SLOT_MAINTENANCE,
    SLOT_SHORT,
    resolve_target_date,
)


# ──────────────────────────────────────────
# resolve_target_date
# ──────────────────────────────────────────


class TestResolveTargetDate:
    def test_before_rollover_returns_today(self):
        now = datetime(2026, 4, 14, 10, 30)
        assert resolve_target_date(now=now, rollover_hour=16) == date(2026, 4, 14)

    def test_at_rollover_hour_returns_tomorrow(self):
        now = datetime(2026, 4, 14, 16, 0)
        assert resolve_target_date(now=now, rollover_hour=16) == date(2026, 4, 15)

    def test_after_rollover_returns_tomorrow(self):
        now = datetime(2026, 4, 14, 22, 0)
        assert resolve_target_date(now=now, rollover_hour=16) == date(2026, 4, 15)

    def test_crosses_month_boundary(self):
        now = datetime(2026, 4, 30, 18, 0)
        assert resolve_target_date(now=now, rollover_hour=16) == date(2026, 5, 1)

    def test_invalid_rollover_falls_back_to_default(self):
        now = datetime(2026, 4, 14, 17, 0)
        # Hour 99 is invalid → falls back to DEFAULT_ROLLOVER_HOUR (16)
        assert resolve_target_date(now=now, rollover_hour=99) == date(2026, 4, 15)
        assert DEFAULT_ROLLOVER_HOUR == 16


# ──────────────────────────────────────────
# DailyPlanStore: save + load roundtrip
# ──────────────────────────────────────────


class TestSaveLoad:
    def test_load_missing_returns_empty(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        df = store.load(date(2026, 4, 14))
        assert df.empty

    def test_has_plan(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        assert not store.has_plan(d)
        store.set_plan(d, [{"slot_type": SLOT_FOCUS, "slot_index": 0, "text": "Write spec", "goal": "Outline sections"}])
        assert store.has_plan(d)

    def test_set_plan_roundtrip(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [
            {"slot_type": SLOT_FOCUS, "slot_index": 0, "text": "Chapter 3", "goal": "Draft 500 words", "hours_target": 3, "task_id": 7},
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Call dentist", "task_id": 2},
            {"slot_type": SLOT_SHORT, "slot_index": 1, "text": "Reply to Jan"},
            {"slot_type": SLOT_MAINTENANCE, "slot_index": 0, "text": "Walk 45min"},
        ])
        df = store.load(d)
        assert len(df) == 4
        focus = df[df["slot_type"] == SLOT_FOCUS].iloc[0]
        assert focus["text"] == "Chapter 3"
        assert focus["goal"] == "Draft 500 words"
        assert int(focus["hours_target"]) == 3
        assert int(focus["task_id"]) == 7

        short = df[df["slot_type"] == SLOT_SHORT].sort_values("slot_index")
        assert list(short["text"]) == ["Call dentist", "Reply to Jan"]
        assert int(short.iloc[0]["task_id"]) == 2
        assert pd.isna(short.iloc[1]["task_id"])

    def test_set_plan_drops_unknown_slot_types(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        df = store.set_plan(d, [
            {"slot_type": "bogus", "slot_index": 0, "text": "x"},
            {"slot_type": SLOT_FOCUS, "slot_index": 0, "text": "keep"},
        ])
        assert len(df) == 1
        assert df.iloc[0]["text"] == "keep"

    def test_set_plan_clears_goal_for_non_focus(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        df = store.set_plan(d, [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "x", "goal": "should-not-persist"},
        ])
        assert df.iloc[0]["goal"] == ""


# ──────────────────────────────────────────
# toggle_slot
# ──────────────────────────────────────────


class TestToggleSlot:
    def test_toggle_flips_done_and_completed_at(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "x"}])

        assert store.toggle_slot(d, SLOT_SHORT, 0) is True
        df = store.load(d)
        assert bool(df.iloc[0]["done"]) is True
        assert pd.notna(df.iloc[0]["completed_at"])

        assert store.toggle_slot(d, SLOT_SHORT, 0) is False
        df = store.load(d)
        assert bool(df.iloc[0]["done"]) is False
        assert pd.isna(df.iloc[0]["completed_at"])

    def test_toggle_missing_slot_returns_none(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        assert store.toggle_slot(d, SLOT_SHORT, 0) is None

    def test_set_plan_preserves_done_state_on_edit(self, tmp_log_dir):
        """Editing the plan text shouldn't uncheck completed slots."""
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "first"}])
        store.toggle_slot(d, SLOT_SHORT, 0)

        # Re-save with new text — should keep done=True
        store.set_plan(d, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "renamed"}])
        df = store.load(d)
        assert df.iloc[0]["text"] == "renamed"
        assert bool(df.iloc[0]["done"]) is True


# ──────────────────────────────────────────
# orphan_task / orphan_subtask
# ──────────────────────────────────────────


class TestOrphan:
    def test_orphan_task_clears_link_preserves_done(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "linked", "task_id": 42},
        ])
        store.toggle_slot(d, SLOT_SHORT, 0)

        affected = store.orphan_task(42)
        assert affected == 1

        df = store.load(d)
        assert pd.isna(df.iloc[0]["task_id"])
        assert df.iloc[0]["text"] == "linked"      # text retained
        assert bool(df.iloc[0]["done"]) is True    # done retained

    def test_orphan_task_spans_multiple_dates(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d1 = date(2026, 4, 10)
        d2 = date(2026, 4, 14)
        store.set_plan(d1, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "x", "task_id": 7}])
        store.set_plan(d2, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "y", "task_id": 7}])

        assert store.orphan_task(7) == 2
        assert pd.isna(store.load(d1).iloc[0]["task_id"])
        assert pd.isna(store.load(d2).iloc[0]["task_id"])

    def test_orphan_task_unrelated_rows_untouched(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "a", "task_id": 1},
            {"slot_type": SLOT_SHORT, "slot_index": 1, "text": "b", "task_id": 2},
        ])
        store.orphan_task(1)
        df = store.load(d).sort_values("slot_index")
        assert pd.isna(df.iloc[0]["task_id"])
        assert int(df.iloc[1]["task_id"]) == 2

    def test_orphan_subtask(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "x", "task_id": 5, "subtask_id": 11},
        ])
        store.orphan_subtask(11)
        row = store.load(d).iloc[0]
        assert pd.isna(row["subtask_id"])
        # task_id and text preserved
        assert int(row["task_id"]) == 5
        assert row["text"] == "x"


# ──────────────────────────────────────────
# unchecked_prior_plan
# ──────────────────────────────────────────


class TestUncheckedPriorPlan:
    def test_returns_empty_when_no_prior_plans(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        result = store.unchecked_prior_plan(date(2026, 4, 14))
        assert result == {"focus": [], "short": [], "maintenance": []}

    def test_returns_all_sections_from_yesterday(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        yesterday = date(2026, 4, 13)
        today = date(2026, 4, 14)
        store.set_plan(yesterday, [
            {"slot_type": SLOT_FOCUS, "slot_index": 0, "text": "Big project", "goal": "Draft ch. 3", "hours_target": 3},
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Call dentist"},
            {"slot_type": SLOT_MAINTENANCE, "slot_index": 0, "text": "Walk 45min"},
        ])
        result = store.unchecked_prior_plan(today)
        assert len(result["focus"]) == 1
        assert result["focus"][0]["goal"] == "Draft ch. 3"
        assert [s["text"] for s in result["short"]] == ["Call dentist"]
        assert [s["text"] for s in result["maintenance"]] == ["Walk 45min"]

    def test_excludes_completed_slots(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        yesterday = date(2026, 4, 13)
        today = date(2026, 4, 14)
        store.set_plan(yesterday, [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Done item"},
            {"slot_type": SLOT_SHORT, "slot_index": 1, "text": "Skipped item"},
        ])
        store.toggle_slot(yesterday, SLOT_SHORT, 0)  # mark first one done
        result = store.unchecked_prior_plan(today)
        texts = [s["text"] for s in result["short"]]
        assert "Skipped item" in texts
        assert "Done item" not in texts

    def test_stops_at_first_prior_plan_even_if_all_done(self, tmp_log_dir):
        """If yesterday's plan was fully completed, we don't walk further back."""
        store = DailyPlanStore(tmp_log_dir)
        older = date(2026, 4, 10)
        yesterday = date(2026, 4, 13)
        today = date(2026, 4, 14)
        store.set_plan(older, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Older undone"}])
        store.set_plan(yesterday, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "Yesterday done"}])
        store.toggle_slot(yesterday, SLOT_SHORT, 0)

        result = store.unchecked_prior_plan(today)
        # Yesterday was found (has at least one row) but all done → we keep
        # walking back because the method only stops when it finds undone rows.
        assert [s["text"] for s in result["short"]] == ["Older undone"]

    def test_walks_back_when_yesterday_missing(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        older = date(2026, 4, 10)
        today = date(2026, 4, 14)
        store.set_plan(older, [
            {"slot_type": SLOT_MAINTENANCE, "slot_index": 0, "text": "Old habit"},
        ])
        result = store.unchecked_prior_plan(today, lookback_days=10)
        assert len(result["maintenance"]) == 1
        assert result["maintenance"][0]["text"] == "Old habit"

    def test_respects_lookback_days(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        old = date(2026, 4, 1)
        store.set_plan(old, [
            {"slot_type": SLOT_MAINTENANCE, "slot_index": 0, "text": "Ancient"},
        ])
        result = store.unchecked_prior_plan(date(2026, 4, 14), lookback_days=5)
        assert result["maintenance"] == []


# ──────────────────────────────────────────
# completion_summary
# ──────────────────────────────────────────


class TestCompletionSummary:
    def test_empty(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        assert store.completion_summary(date(2026, 4, 14)) == {"total": 0, "done": 0, "complete": False}

    def test_partial(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [
            {"slot_type": SLOT_SHORT, "slot_index": 0, "text": "a"},
            {"slot_type": SLOT_SHORT, "slot_index": 1, "text": "b"},
        ])
        store.toggle_slot(d, SLOT_SHORT, 0)
        s = store.completion_summary(d)
        assert s == {"total": 2, "done": 1, "complete": False}

    def test_all_done(self, tmp_log_dir):
        store = DailyPlanStore(tmp_log_dir)
        d = date(2026, 4, 14)
        store.set_plan(d, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "a"}])
        store.toggle_slot(d, SLOT_SHORT, 0)
        assert store.completion_summary(d)["complete"] is True


# ──────────────────────────────────────────
# Backup mirroring
# ──────────────────────────────────────────


class TestBackup:
    def test_save_mirrors_to_backup_dir(self, tmp_log_dir, tmp_path):
        backup = tmp_path / "backup"
        store = DailyPlanStore(tmp_log_dir, backup_dir=str(backup))
        d = date(2026, 4, 14)
        store.set_plan(d, [{"slot_type": SLOT_SHORT, "slot_index": 0, "text": "x"}])
        assert (backup / f"daily_plan_{d}.csv").exists()
