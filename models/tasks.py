"""Task and subtask CRUD operations backed by CSV storage."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd

from models.csv_store import (
    SUBTASK_COLUMNS,
    TASK_COLUMNS,
    current_timestamp,
    load_latest,
    normalize,
    save_daily,
)

ANNOTATION_ORDER = ["Personal", "Work", "Official", "Misc"]
TIME_SENSITIVE = "Time Sensitive"
RECURRENCE_INTERVAL_DAYS = {
    "daily": 1,
    "every_two_days": 2,
    "weekly": 7,
    "biweekly": 14,
}


class TaskStore:
    """Manages tasks and subtasks with CSV persistence."""

    def __init__(self, log_dir: str, backup_dir: str | None = None):
        self.log_dir = log_dir
        self.backup_dir = backup_dir
        self._tasks: pd.DataFrame | None = None
        self._subtasks: pd.DataFrame | None = None
        self._auto_shortlist_done = False

    @property
    def tasks(self) -> pd.DataFrame:
        if self._tasks is None:
            self._tasks = load_latest(self.log_dir, "tasks", TASK_COLUMNS)
            self._assign_order_if_missing()
            self._auto_shortlist_due_tasks()
        return self._tasks

    @tasks.setter
    def tasks(self, df: pd.DataFrame):
        self._tasks = normalize(df, TASK_COLUMNS)

    @property
    def subtasks(self) -> pd.DataFrame:
        if self._subtasks is None:
            self._subtasks = load_latest(self.log_dir, "subtasks", SUBTASK_COLUMNS)
        return self._subtasks

    @subtasks.setter
    def subtasks(self, df: pd.DataFrame):
        self._subtasks = normalize(df, SUBTASK_COLUMNS)

    def _assign_order_if_missing(self):
        """Assign order numbers within annotation groups if all are 0/NA."""
        df = self._tasks
        if df.empty:
            return
        if df["order"].isna().all() or (df["order"] == 0).all():
            df["order"] = df.groupby("annotation").cumcount() + 1

    def save(self):
        """Persist current state to today's CSV files."""
        save_daily(self.tasks, self.log_dir, "tasks", backup_dir=self.backup_dir)
        save_daily(self.subtasks, self.log_dir, "subtasks", backup_dir=self.backup_dir)

    # --- Task CRUD ---

    def add_task(
        self,
        text: str,
        annotation: str,
        due_date: str = "",
        due_time: str = "",
        recurrence: str = "none",
        calendar_id: str = "",
        calendar_name: str = "",
        skip_recent_duplicate_check: bool = False,
    ) -> dict | None:
        """Add a new task. Returns the new task dict, or None if duplicate."""
        text = text.strip()
        if not text:
            return None

        df = self.tasks

        # Prevent double-add within 2 seconds
        if not skip_recent_duplicate_check and not df.empty:
            last = df.iloc[-1]
            if (
                last["task"] == text
                and pd.notna(last["created_at"])
                and (datetime.now() - last["created_at"].to_pydatetime()).total_seconds() < 2
            ):
                return None

        new_id = 1 if df.empty else int(df["id"].max()) + 1

        # Calculate order within annotation group
        group = df[df["annotation"] == annotation]
        max_order = group["order"].max() if not group.empty else 0
        new_order = (int(max_order) + 1) if pd.notna(max_order) else 1

        new_row = pd.DataFrame([{
            "id": new_id,
            "task": text,
            "annotation": annotation,
            "order": new_order,
            "done": False,
            "due_date": due_date,
            "due_time": due_time,
            "recurrence": recurrence if recurrence else "none",
            "calendar_id": calendar_id,
            "calendar_name": calendar_name,
            "calendar_event_id": "",
            "calendar_sync_state": "none",
            "calendar_last_error": "",
            "last_synced_at": pd.NaT,
            "created_at": current_timestamp(),
            "completed_at": pd.NaT,
        }])

        self.tasks = pd.concat([df, new_row], ignore_index=True)
        self.save()
        return self.tasks.iloc[-1].to_dict()

    def toggle_task(self, task_id: int) -> bool:
        """Toggle a task's done state. Returns new done state."""
        df = self.tasks
        idx = df.index[df["id"] == task_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        new_done = not bool(df.at[i, "done"])
        df.at[i, "done"] = new_done
        df.at[i, "completed_at"] = current_timestamp() if new_done else pd.NaT
        self.save()

        # Spawn next occurrence for recurring Time Sensitive tasks
        if new_done:
            row = df.iloc[i]
            if (
                row["annotation"] == TIME_SENSITIVE
                and row["recurrence"] not in ("none", "")
                and row["due_date"]
            ):
                next_due = self._next_due_date(row["due_date"], row["recurrence"])
                self.add_task(
                    row["task"],
                    TIME_SENSITIVE,
                    due_date=next_due,
                    due_time=row["due_time"],
                    recurrence=row["recurrence"],
                    calendar_id=str(row.get("calendar_id", "") or ""),
                    calendar_name=str(row.get("calendar_name", "") or ""),
                    skip_recent_duplicate_check=True,
                )

        return new_done

    def archive_task(self, task_id: int) -> bool:
        """Archive a task so it is hidden from all views. Returns True if found."""
        df = self.tasks
        idx = df.index[df["id"] == task_id]
        if len(idx) != 1:
            return False
        df.at[idx[0], "archived"] = True
        self.save()
        return True

    def delete_task(self, task_id: int) -> bool:
        """Permanently delete a task and its subtasks. Returns True if found."""
        df = self.tasks
        if task_id not in df["id"].values:
            return False

        self.tasks = df[df["id"] != task_id].reset_index(drop=True)
        self.subtasks = self.subtasks[
            self.subtasks["parent_id"] != task_id
        ].reset_index(drop=True)
        self.save()
        return True

    def get_task(self, task_id: int) -> dict | None:
        """Return a single task row as a plain dict."""
        row = self.tasks[self.tasks["id"] == task_id]
        if row.empty:
            return None
        return row.iloc[0].to_dict()

    def update_calendar_sync(
        self,
        task_id: int,
        *,
        calendar_id: str,
        calendar_name: str,
        calendar_event_id: str,
        calendar_sync_state: str,
        calendar_last_error: str = "",
        last_synced_at: pd.Timestamp | None = None,
    ) -> bool:
        """Persist calendar sync metadata for a task."""
        df = self.tasks
        idx = df.index[df["id"] == task_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        df.at[i, "calendar_id"] = calendar_id
        df.at[i, "calendar_name"] = calendar_name
        df.at[i, "calendar_event_id"] = calendar_event_id
        df.at[i, "calendar_sync_state"] = calendar_sync_state
        df.at[i, "calendar_last_error"] = calendar_last_error
        df.at[i, "last_synced_at"] = last_synced_at if last_synced_at is not None else current_timestamp()
        self.save()
        return True

    def update_time_sensitive_schedule(
        self,
        task_id: int,
        *,
        due_date: str,
        due_time: str,
    ) -> bool:
        """Update the schedule fields for a Time Sensitive task."""
        df = self.tasks
        idx = df.index[df["id"] == task_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        if str(df.at[i, "annotation"]) != TIME_SENSITIVE:
            return False

        df.at[i, "due_date"] = due_date.strip()
        df.at[i, "due_time"] = due_time.strip()
        self.save()
        return True

    def mark_calendar_sync_error(self, task_id: int, error_message: str) -> bool:
        """Store a calendar sync error without clearing prior successful metadata."""
        existing = self.get_task(task_id)
        if existing is None:
            return False
        return self.update_calendar_sync(
            task_id,
            calendar_id=str(existing.get("calendar_id", "") or ""),
            calendar_name=str(existing.get("calendar_name", "") or ""),
            calendar_event_id=str(existing.get("calendar_event_id", "") or ""),
            calendar_sync_state="error",
            calendar_last_error=error_message,
        )

    def reorder_tasks(self, annotation: str, ordered_ids: list[int]):
        """Set new order for tasks within an annotation group."""
        df = self.tasks
        for new_order, tid in enumerate(ordered_ids, start=1):
            mask = (df["id"] == tid) & (df["annotation"] == annotation)
            df.loc[mask, "order"] = new_order
        self.save()

    # --- Filtered views ---

    def _active(self) -> pd.DataFrame:
        """Return non-archived tasks."""
        return self.tasks[~self.tasks["archived"]]

    def get_undone(self) -> pd.DataFrame:
        """Get all undone, non-archived tasks (excluding Time Sensitive), ordered by annotation group and order."""
        df = self._active()
        df = df[~df["done"] & (df["annotation"] != TIME_SENSITIVE)].copy()
        return df.sort_values(["annotation", "order"])

    def get_created_today(self) -> pd.DataFrame:
        """Get non-archived tasks created today."""
        today = pd.Timestamp.now().normalize()
        df = self._active().copy()
        return df[df["created_at"].dt.normalize() == today]

    def get_completed_today(self) -> pd.DataFrame:
        """Get non-archived tasks completed today."""
        today = pd.Timestamp.now().normalize()
        df = self._active().copy()
        return df[
            df["done"]
            & df["completed_at"].notna()
            & (df["completed_at"].dt.normalize() == today)
        ]

    # --- Time Sensitive helpers ---

    @staticmethod
    def _next_due_date(current_due: str, recurrence: str) -> str:
        """Calculate the next due date based on recurrence pattern."""
        d = date.fromisoformat(current_due)
        interval_days = RECURRENCE_INTERVAL_DAYS.get(recurrence)
        if interval_days is not None:
            return (d + timedelta(days=interval_days)).isoformat()
        if recurrence == "monthly":
            month = d.month + 1
            year = d.year + (month - 1) // 12
            month = (month - 1) % 12 + 1
            day = min(d.day, [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                              31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
            return date(year, month, day).isoformat()
        return current_due

    def _task_occurs_on_date(self, row: pd.Series, target_date: date) -> bool:
        """Return whether a Time Sensitive task should appear on a target calendar date."""
        raw_due = row.get("due_date", "")
        if pd.isna(raw_due):
            return False

        raw_due = str(raw_due).strip()
        if not raw_due:
            return False

        try:
            due = date.fromisoformat(raw_due)
        except ValueError:
            return False

        recurrence = row.get("recurrence", "none")
        if pd.isna(recurrence):
            recurrence = "none"
        recurrence = str(recurrence or "none")

        if recurrence == "none":
            return due == target_date
        if target_date < due:
            return False

        interval_days = RECURRENCE_INTERVAL_DAYS.get(recurrence)
        if interval_days is not None:
            return (target_date - due).days % interval_days == 0

        if recurrence == "monthly":
            current = due
            while current < target_date:
                current = date.fromisoformat(self._next_due_date(current.isoformat(), recurrence))
            return current == target_date

        return due == target_date

    def get_time_sensitive_undone(self) -> pd.DataFrame:
        """Get undone, non-archived Time Sensitive tasks sorted by due date."""
        df = self._active()
        df = df[~df["done"] & (df["annotation"] == TIME_SENSITIVE)].copy()
        return df.sort_values("due_date", na_position="last")

    def get_tasks_for_date(self, target_date: date) -> pd.DataFrame:
        """Get undone Time Sensitive tasks due on a specific date."""
        df = self.get_time_sensitive_undone()
        if df.empty:
            return df
        matches = df.apply(lambda row: self._task_occurs_on_date(row, target_date), axis=1)
        return df[matches].copy()

    def get_calendar_data(self, num_days: int = 7) -> list[dict]:
        """Build calendar strip data: one entry per day with task counts."""
        today = date.today()
        ts_tasks = self.get_time_sensitive_undone()
        result = []
        for offset in range(num_days):
            d = today + timedelta(days=offset)
            if ts_tasks.empty:
                count = 0
            else:
                count = int(ts_tasks.apply(lambda row: self._task_occurs_on_date(row, d), axis=1).sum())
            result.append({
                "date": d,
                "date_str": d.isoformat(),
                "weekday": d.strftime("%a"),
                "day_num": d.day,
                "month_abbr": d.strftime("%b"),
                "task_count": count,
                "is_today": offset == 0,
            })
        return result

    def get_due_soon_time_sensitive_tasks(self) -> pd.DataFrame:
        """Get undone Time Sensitive tasks occurring today or tomorrow."""
        today = date.today()
        tomorrow = today + timedelta(days=1)
        today_df = self.get_tasks_for_date(today).copy()
        tomorrow_df = self.get_tasks_for_date(tomorrow).copy()

        if not today_df.empty:
            today_df["shortlist_due_bucket"] = "today"
        if not tomorrow_df.empty:
            tomorrow_df["shortlist_due_bucket"] = "tomorrow"

        combined = pd.concat([today_df, tomorrow_df], ignore_index=True)
        if combined.empty:
            return combined

        combined = combined.drop_duplicates(subset=["id"], keep="first")
        return combined.sort_values(["shortlist_due_bucket", "due_date", "order"], na_position="last")

    def _auto_shortlist_due_tasks(self):
        """Auto-shortlist subtasks of Time Sensitive tasks due today or tomorrow."""
        if self._auto_shortlist_done:
            return
        self._auto_shortlist_done = True

        df = self._tasks
        if df is None or df.empty:
            return

        today = date.today()
        tomorrow = today + timedelta(days=1)
        due_dates = {today.isoformat(), tomorrow.isoformat()}

        ts_mask = (
            (df["annotation"] == TIME_SENSITIVE)
            & ~df["done"]
            & ~df["archived"]
            & df["due_date"].isin(due_dates)
        )
        if not ts_mask.any():
            return

        ts_ids = set(df.loc[ts_mask, "id"].astype(int))

        # Access subtasks directly to avoid infinite recursion
        if self._subtasks is None:
            self._subtasks = load_latest(self.log_dir, "subtasks", SUBTASK_COLUMNS)

        st = self._subtasks
        if st.empty:
            return

        subs_mask = (
            st["parent_id"].isin(ts_ids)
            & ~st["done"]
            & ~st["shortlisted"]
        )
        if not subs_mask.any():
            return

        st.loc[subs_mask, "shortlisted"] = True
        st.loc[subs_mask, "shortlist_added_at"] = current_timestamp()
        save_daily(st, self.log_dir, "subtasks", backup_dir=self.backup_dir)

    # --- Subtask CRUD ---

    def add_subtask(self, parent_id: int, title: str) -> dict | None:
        """Add a subtask to a task."""
        title = title.strip()
        if not title:
            return None

        st = self.subtasks
        new_id = 1 if st.empty else int(st["sub_id"].max()) + 1

        new_row = pd.DataFrame([{
            "sub_id": new_id,
            "parent_id": parent_id,
            "title": title,
            "done": False,
            "shortlisted": False,
            "shortlist_added_at": pd.NaT,
            "created_at": current_timestamp(),
            "completed_at": pd.NaT,
        }])

        self.subtasks = pd.concat([st, new_row], ignore_index=True)
        self.save()
        return self.subtasks.iloc[-1].to_dict()

    def toggle_subtask(self, sub_id: int) -> bool:
        """Toggle a subtask's done state."""
        st = self.subtasks
        idx = st.index[st["sub_id"] == sub_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        new_done = not bool(st.at[i, "done"])
        st.at[i, "done"] = new_done
        st.at[i, "completed_at"] = current_timestamp() if new_done else pd.NaT
        self.save()
        return new_done

    def delete_subtask(self, sub_id: int) -> bool:
        """Delete a subtask."""
        st = self.subtasks
        if sub_id not in st["sub_id"].values:
            return False
        self.subtasks = st[st["sub_id"] != sub_id].reset_index(drop=True)
        self.save()
        return True

    def get_subtasks_for(self, parent_id: int) -> pd.DataFrame:
        """Get all subtasks for a given task."""
        return self.subtasks[self.subtasks["parent_id"] == parent_id]

    def shortlist_subtask(self, sub_id: int) -> bool:
        """Add a subtask to the shortlist if it belongs to a non-shopping task."""
        st = self.subtasks
        idx = st.index[st["sub_id"] == sub_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        parent_id = int(st.at[i, "parent_id"])
        task_row = self.tasks[self.tasks["id"] == parent_id]
        if task_row.empty or task_row.iloc[0]["annotation"] == "Shopping list":
            return False

        st.at[i, "shortlisted"] = True
        st.at[i, "shortlist_added_at"] = current_timestamp()
        self.save()
        return True

    def unshortlist_subtask(self, sub_id: int) -> bool:
        """Remove a subtask from the shortlist without deleting it."""
        st = self.subtasks
        idx = st.index[st["sub_id"] == sub_id]
        if len(idx) != 1:
            return False

        i = idx[0]
        st.at[i, "shortlisted"] = False
        st.at[i, "shortlist_added_at"] = pd.NaT
        self.save()
        return True

    def get_shortlisted_subtasks(self) -> pd.DataFrame:
        """Get unfinished shortlisted subtasks with parent task context."""
        self.tasks
        st = self.subtasks.copy()
        if st.empty:
            return st

        shortlisted = st[st["shortlisted"] & ~st["done"]].copy()
        if shortlisted.empty:
            return shortlisted

        task_context = self._active()[["id", "task", "annotation"]].rename(
            columns={"id": "parent_id", "task": "parent_task", "annotation": "parent_annotation"}
        )
        shortlisted = shortlisted.merge(task_context, on="parent_id", how="inner")
        shortlisted = shortlisted[shortlisted["parent_annotation"] != "Shopping list"]
        shortlisted = shortlisted.sort_values(
            ["shortlist_added_at", "created_at"],
            ascending=[True, True],
            na_position="last",
        )
        return shortlisted.reset_index(drop=True)
