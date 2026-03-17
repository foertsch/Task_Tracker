"""Task and subtask CRUD operations backed by CSV storage."""

from __future__ import annotations

from datetime import datetime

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


class TaskStore:
    """Manages tasks and subtasks with CSV persistence."""

    def __init__(self, log_dir: str):
        self.log_dir = log_dir
        self._tasks: pd.DataFrame | None = None
        self._subtasks: pd.DataFrame | None = None

    @property
    def tasks(self) -> pd.DataFrame:
        if self._tasks is None:
            self._tasks = load_latest(self.log_dir, "tasks", TASK_COLUMNS)
            self._assign_order_if_missing()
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
        save_daily(self.tasks, self.log_dir, "tasks")
        save_daily(self.subtasks, self.log_dir, "subtasks")

    # --- Task CRUD ---

    def add_task(self, text: str, annotation: str) -> dict | None:
        """Add a new task. Returns the new task dict, or None if duplicate."""
        text = text.strip()
        if not text:
            return None

        df = self.tasks

        # Prevent double-add within 2 seconds
        if not df.empty:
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
        return new_done

    def delete_task(self, task_id: int) -> bool:
        """Delete a task and its subtasks. Returns True if found."""
        df = self.tasks
        if task_id not in df["id"].values:
            return False

        self.tasks = df[df["id"] != task_id].reset_index(drop=True)
        self.subtasks = self.subtasks[
            self.subtasks["parent_id"] != task_id
        ].reset_index(drop=True)
        self.save()
        return True

    def reorder_tasks(self, annotation: str, ordered_ids: list[int]):
        """Set new order for tasks within an annotation group."""
        df = self.tasks
        for new_order, tid in enumerate(ordered_ids, start=1):
            mask = (df["id"] == tid) & (df["annotation"] == annotation)
            df.loc[mask, "order"] = new_order
        self.save()

    # --- Filtered views ---

    def get_undone(self) -> pd.DataFrame:
        """Get all undone tasks, ordered by annotation group and order."""
        df = self.tasks[~self.tasks["done"]].copy()
        return df.sort_values(["annotation", "order"])

    def get_created_today(self) -> pd.DataFrame:
        """Get tasks created today."""
        today = pd.Timestamp.now().normalize()
        df = self.tasks.copy()
        return df[df["created_at"].dt.normalize() == today]

    def get_completed_today(self) -> pd.DataFrame:
        """Get tasks completed today."""
        today = pd.Timestamp.now().normalize()
        df = self.tasks.copy()
        return df[
            df["done"]
            & df["completed_at"].notna()
            & (df["completed_at"].dt.normalize() == today)
        ]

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
        st = self.subtasks.copy()
        if st.empty:
            return st

        shortlisted = st[st["shortlisted"] & ~st["done"]].copy()
        if shortlisted.empty:
            return shortlisted

        task_context = self.tasks[["id", "task", "annotation"]].rename(
            columns={"id": "parent_id", "task": "parent_task", "annotation": "parent_annotation"}
        )
        shortlisted = shortlisted.merge(task_context, on="parent_id", how="left")
        shortlisted = shortlisted[shortlisted["parent_annotation"] != "Shopping list"]
        shortlisted = shortlisted.sort_values(
            ["shortlist_added_at", "created_at"],
            ascending=[True, True],
            na_position="last",
        )
        return shortlisted.reset_index(drop=True)
