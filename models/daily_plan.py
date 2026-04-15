"""Daily 3/3/3 plan store — CSV-backed, one plan per target date.

Inspired by Oliver Burkeman's 3/3/3 method: each working day, pick a single
focus project, a few short tasks, and a few maintenance activities. See
`The Imperfectionist: 3/3/3, a method for structuring the day`.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta

import pandas as pd

from models.csv_store import (
    DAILY_PLAN_COLUMNS,
    TIMESTAMP_FORMAT,
    current_timestamp,
    daily_path,
    ensure_log_dir,
    mark_schema_version,
    normalize,
)

SLOT_FOCUS = "focus"
SLOT_SHORT = "short"
SLOT_MAINTENANCE = "maintenance"
SLOT_TYPES = (SLOT_FOCUS, SLOT_SHORT, SLOT_MAINTENANCE)

DEFAULT_COUNTS = {SLOT_FOCUS: 1, SLOT_SHORT: 3, SLOT_MAINTENANCE: 3}
DEFAULT_ROLLOVER_HOUR = 16
DEFAULT_FOCUS_HOURS = 3


def resolve_target_date(
    now: datetime | None = None,
    rollover_hour: int = DEFAULT_ROLLOVER_HOUR,
) -> date:
    """Return today's date, or tomorrow if `now` is at/after the rollover hour."""
    if now is None:
        now = datetime.now()
    if not (0 <= rollover_hour <= 23):
        rollover_hour = DEFAULT_ROLLOVER_HOUR
    if now.hour >= rollover_hour:
        return (now + timedelta(days=1)).date()
    return now.date()


def _plan_path(log_dir: str, target_date: date) -> str:
    return daily_path(log_dir, "daily_plan", target_date)


def _write_plan(df: pd.DataFrame, path: str) -> None:
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            out[col] = out[col].dt.strftime(TIMESTAMP_FORMAT)
            out[col] = out[col].where(out[col].notna(), other=None)
    out.to_csv(path, index=False)
    mark_schema_version(os.path.dirname(path), "daily_plan")


class DailyPlanStore:
    """CRUD for 3/3/3 daily plans, one CSV per target date."""

    def __init__(self, log_dir: str, backup_dir: str | None = None):
        self.log_dir = log_dir
        self.backup_dir = backup_dir

    # ── Load / save ──────────────────────────────

    def load(self, target_date: date) -> pd.DataFrame:
        """Load the plan for a specific date. Returns empty DataFrame if none."""
        path = _plan_path(self.log_dir, target_date)
        if not os.path.exists(path):
            return normalize(None, DAILY_PLAN_COLUMNS)
        try:
            return normalize(pd.read_csv(path), DAILY_PLAN_COLUMNS)
        except Exception:
            return normalize(None, DAILY_PLAN_COLUMNS)

    def save(self, target_date: date, df: pd.DataFrame) -> None:
        """Write a plan DataFrame to this target date's CSV (and backup if configured)."""
        ensure_log_dir(self.log_dir)
        df = normalize(df, DAILY_PLAN_COLUMNS)
        _write_plan(df, _plan_path(self.log_dir, target_date))
        if self.backup_dir and os.path.realpath(self.backup_dir) != os.path.realpath(self.log_dir):
            try:
                ensure_log_dir(self.backup_dir)
                _write_plan(df, _plan_path(self.backup_dir, target_date))
            except OSError:
                pass

    def has_plan(self, target_date: date) -> bool:
        return os.path.exists(_plan_path(self.log_dir, target_date))

    # ── Mutations ────────────────────────────────

    def set_plan(self, target_date: date, slots: list[dict]) -> pd.DataFrame:
        """Replace the whole plan for a date with a list of slot dicts.

        Each slot dict may include: slot_type, slot_index, task_id, subtask_id,
        text, goal, hours_target. `done` and timestamps are preserved from any
        existing row with the same (slot_type, slot_index) key.
        """
        existing = self.load(target_date)
        existing_by_key: dict[tuple[str, int], pd.Series] = {}
        if not existing.empty:
            for _, row in existing.iterrows():
                key = (str(row["slot_type"]), int(row["slot_index"]))
                existing_by_key[key] = row

        now = current_timestamp()
        rows: list[dict] = []
        for slot in slots:
            slot_type = str(slot.get("slot_type", "")).strip()
            if slot_type not in SLOT_TYPES:
                continue
            try:
                slot_index = int(slot.get("slot_index", 0))
            except (TypeError, ValueError):
                continue

            prior = existing_by_key.get((slot_type, slot_index))
            done = bool(prior["done"]) if prior is not None else False
            completed_at = prior["completed_at"] if prior is not None and done else pd.NaT
            created_at = prior["created_at"] if prior is not None and pd.notna(prior["created_at"]) else now

            task_id = slot.get("task_id")
            subtask_id = slot.get("subtask_id")
            rows.append({
                "slot_type": slot_type,
                "slot_index": slot_index,
                "task_id": int(task_id) if task_id not in (None, "", "None") and pd.notna(task_id) else pd.NA,
                "subtask_id": int(subtask_id) if subtask_id not in (None, "", "None") and pd.notna(subtask_id) else pd.NA,
                "text": str(slot.get("text", "") or "").strip(),
                "goal": str(slot.get("goal", "") or "").strip() if slot_type == SLOT_FOCUS else "",
                "hours_target": int(slot.get("hours_target", DEFAULT_FOCUS_HOURS)) if slot_type == SLOT_FOCUS else pd.NA,
                "done": done,
                "created_at": created_at,
                "completed_at": completed_at,
            })

        df = pd.DataFrame(rows)
        df = normalize(df, DAILY_PLAN_COLUMNS)
        self.save(target_date, df)
        return df

    def toggle_slot(self, target_date: date, slot_type: str, slot_index: int) -> bool | None:
        """Flip done state for a slot. Returns the new done state, or None if slot missing."""
        df = self.load(target_date)
        if df.empty:
            return None
        mask = (df["slot_type"] == slot_type) & (df["slot_index"].astype("Int64") == slot_index)
        idx = df.index[mask]
        if len(idx) != 1:
            return None
        i = idx[0]
        new_done = not bool(df.at[i, "done"])
        df.at[i, "done"] = new_done
        df.at[i, "completed_at"] = current_timestamp() if new_done else pd.NaT
        self.save(target_date, df)
        return new_done

    def orphan_task(self, task_id: int) -> int:
        """Clear task_id/subtask_id references to a task in all plan files.

        Preserves `done` state and slot text (cached label becomes free-text).
        Returns the number of slot rows affected across all dates.
        """
        if not os.path.isdir(self.log_dir):
            return 0

        affected = 0
        for name in os.listdir(self.log_dir):
            if not (name.startswith("daily_plan_") and name.endswith(".csv")):
                continue
            # Parse date out of filename: daily_plan_YYYY-MM-DD.csv
            try:
                date_str = name[len("daily_plan_"):-len(".csv")]
                d = date.fromisoformat(date_str)
            except ValueError:
                continue

            df = self.load(d)
            if df.empty:
                continue
            mask = (df["task_id"].astype("Int64") == task_id)
            if not mask.any():
                continue
            df.loc[mask, "task_id"] = pd.NA
            df.loc[mask, "subtask_id"] = pd.NA
            affected += int(mask.sum())
            self.save(d, df)
        return affected

    def orphan_subtask(self, subtask_id: int) -> int:
        """Clear subtask_id references; preserves done state and text."""
        if not os.path.isdir(self.log_dir):
            return 0
        affected = 0
        for name in os.listdir(self.log_dir):
            if not (name.startswith("daily_plan_") and name.endswith(".csv")):
                continue
            try:
                d = date.fromisoformat(name[len("daily_plan_"):-len(".csv")])
            except ValueError:
                continue
            df = self.load(d)
            if df.empty:
                continue
            mask = (df["subtask_id"].astype("Int64") == subtask_id)
            if not mask.any():
                continue
            df.loc[mask, "subtask_id"] = pd.NA
            affected += int(mask.sum())
            self.save(d, df)
        return affected

    # ── Prefill helpers ──────────────────────────

    def unchecked_prior_plan(
        self,
        target_date: date,
        lookback_days: int = 14,
    ) -> dict[str, list[dict]]:
        """Find the most recent prior plan and return its *undone* slots grouped by section.

        Returns a dict keyed by slot_type with ordered lists of dicts:
            {"focus": [...], "short": [...], "maintenance": [...]}
        Each dict has: text, goal, hours_target, task_id, subtask_id.

        Walks back up to `lookback_days` until it finds a plan containing at least
        one undone slot (so fully-completed plans don't block earlier suggestions).
        Returns empty sections if no usable prior plan is found.
        """
        empty: dict[str, list[dict]] = {t: [] for t in SLOT_TYPES}
        for offset in range(1, lookback_days + 1):
            d = target_date - timedelta(days=offset)
            df = self.load(d)
            if df.empty:
                continue

            undone = df[df["done"] == False].copy()  # noqa: E712
            if undone.empty:
                continue

            out: dict[str, list[dict]] = {t: [] for t in SLOT_TYPES}
            for _, row in undone.sort_values(["slot_type", "slot_index"]).iterrows():
                slot_type = str(row["slot_type"])
                if slot_type not in SLOT_TYPES:
                    continue
                text = str(row.get("text", "") or "").strip()
                goal = str(row.get("goal", "") or "").strip()
                if not text and not goal:
                    continue
                out[slot_type].append({
                    "text": text,
                    "goal": goal,
                    "hours_target": int(row["hours_target"]) if pd.notna(row.get("hours_target")) else DEFAULT_FOCUS_HOURS,
                    "task_id": int(row["task_id"]) if pd.notna(row["task_id"]) else None,
                    "subtask_id": int(row["subtask_id"]) if pd.notna(row["subtask_id"]) else None,
                })
            return out
        return empty

    # ── Completion stats ─────────────────────────

    def completion_summary(self, target_date: date) -> dict:
        """Return {'total': n, 'done': k, 'complete': bool} for a target date."""
        df = self.load(target_date)
        if df.empty:
            return {"total": 0, "done": 0, "complete": False}
        total = int(len(df))
        done = int(df["done"].fillna(False).sum())
        return {"total": total, "done": done, "complete": total > 0 and done == total}
