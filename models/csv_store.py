"""Shared CSV read/write utilities with schema normalization."""

from __future__ import annotations

import os
import re
import json
import logging
from datetime import date, datetime
from typing import Dict, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# --- Schema definitions ---

TASK_COLUMNS = {
    "id": "Int64",
    "task": "string",
    "annotation": "string",
    "order": "Int64",
    "done": "boolean",
    "archived": "boolean",
    "due_date": "string",
    "due_time": "string",
    "recurrence": "string",
    "calendar_id": "string",
    "calendar_name": "string",
    "calendar_event_id": "string",
    "calendar_sync_state": "string",
    "calendar_last_error": "string",
    "last_synced_at": "datetime64[ns]",
    "created_at": "datetime64[ns]",
    "completed_at": "datetime64[ns]",
}

SUBTASK_COLUMNS = {
    "sub_id": "Int64",
    "parent_id": "Int64",
    "title": "string",
    "done": "boolean",
    "shortlisted": "boolean",
    "shortlist_added_at": "datetime64[ns]",
    "created_at": "datetime64[ns]",
    "completed_at": "datetime64[ns]",
}

WORKOUT_COLUMNS = {
    "workout_id": "Int64",
    "workout_type": "string",
    "notes": "string",
    "exercise": "string",
    "repetitions": "Int64",
    "set_count": "Int64",
    "duration_minutes": "Int64",
    "distance_km": "float64",
    "calories": "float64",
    "done": "boolean",
    "created_at": "datetime64[ns]",
    "completed_at": "datetime64[ns]",
}

WORKOUT_SET_COLUMNS = {
    "set_id": "Int64",
    "workout_id": "Int64",
    "label": "string",
    "done": "boolean",
    "created_at": "datetime64[ns]",
    "completed_at": "datetime64[ns]",
}

DAILY_PLAN_COLUMNS = {
    "slot_type": "string",
    "slot_index": "Int64",
    "task_id": "Int64",
    "subtask_id": "Int64",
    "text": "string",
    "goal": "string",
    "hours_target": "Int64",
    "done": "boolean",
    "created_at": "datetime64[ns]",
    "completed_at": "datetime64[ns]",
}

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
SCHEMA_VERSIONS = {
    "tasks": 4,
    "subtasks": 2,
    "workouts": 2,
    "workout_sets": 1,
    "daily_plan": 1,
}


def _empty_df(schema: dict) -> pd.DataFrame:
    """Create an empty DataFrame with the correct column types."""
    df = pd.DataFrame({col: pd.Series(dtype=dtype) for col, dtype in schema.items()})
    return df


def current_timestamp() -> pd.Timestamp:
    """Return a consistent wall-clock timestamp for model writes."""
    return pd.Timestamp.now().floor("s")


def normalize(df: pd.DataFrame | None, schema: dict) -> pd.DataFrame:
    """Ensure a DataFrame matches the expected schema, adding missing columns with defaults."""
    if df is None or df.empty:
        return _empty_df(schema)

    # Add missing columns
    for col, dtype in schema.items():
        if col not in df.columns:
            if dtype == "boolean":
                df[col] = False
            elif dtype in ("Int64", "float64"):
                df[col] = pd.NA
            elif dtype == "string":
                df[col] = ""
            elif "datetime" in dtype:
                df[col] = pd.NaT
            else:
                df[col] = pd.NA

    # Coerce types
    for col, dtype in schema.items():
        if col in df.columns:
            if dtype == "boolean":
                df[col] = df[col].map(
                    lambda v: _parse_bool(v) if not isinstance(v, bool) else v
                )
                df[col] = df[col].astype("boolean")
            elif "datetime" in dtype:
                df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
                df[col] = df[col].astype(dtype)
            elif dtype == "Int64":
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
            elif dtype == "float64":
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
            else:
                if dtype == "string":
                    df[col] = df[col].fillna("")
                df[col] = df[col].astype(dtype)

    # Default empty recurrence to "none"
    if "recurrence" in df.columns:
        df["recurrence"] = df["recurrence"].fillna("").replace("", "none")
    if "calendar_sync_state" in df.columns:
        df["calendar_sync_state"] = df["calendar_sync_state"].fillna("").replace("", "none")

    # Keep only schema columns, in order
    df = df[[c for c in schema if c in df.columns]]
    return df


def _parse_bool(v) -> bool:
    """Parse various boolean representations from CSV."""
    if pd.isna(v):
        return False
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.upper() in ("TRUE", "1", "YES")
    return bool(v)


# --- File path helpers ---


def daily_path(log_dir: str, prefix: str, d: date | None = None) -> str:
    """Get path for a daily CSV file."""
    d = d or date.today()
    return os.path.join(log_dir, f"{prefix}_{d}.csv")


def ensure_log_dir(log_dir: str) -> None:
    """Create log directory if it doesn't exist."""
    os.makedirs(log_dir, exist_ok=True)


def schema_versions_path(log_dir: str) -> str:
    """Get path for schema version metadata."""
    return os.path.join(log_dir, "_schema_versions.json")


def load_schema_versions(log_dir: str) -> dict:
    """Load per-prefix schema version metadata."""
    path = schema_versions_path(log_dir)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_schema_versions(log_dir: str, versions: dict) -> None:
    """Persist per-prefix schema version metadata."""
    ensure_log_dir(log_dir)
    path = schema_versions_path(log_dir)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(versions, handle, indent=2, sort_keys=True)


def mark_schema_version(log_dir: str, prefix: str) -> None:
    """Record the current schema version for a dataset prefix."""
    versions = load_schema_versions(log_dir)
    versions[prefix] = SCHEMA_VERSIONS.get(prefix, 1)
    save_schema_versions(log_dir, versions)


def _write_daily_dataset(df: pd.DataFrame, path: str, prefix: str) -> None:
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            out[col] = out[col].dt.strftime(TIMESTAMP_FORMAT)
            out[col] = out[col].where(out[col].notna(), other=None)

    out.to_csv(path, index=False)
    mark_schema_version(os.path.dirname(path), prefix)


# --- Load / Save ---


def load_latest(log_dir: str, prefix: str, schema: dict) -> pd.DataFrame:
    """Load today's CSV, or the most recent one if today's doesn't exist."""
    today_file = daily_path(log_dir, prefix)

    if os.path.exists(today_file):
        try:
            df = pd.read_csv(today_file)
            out = normalize(df, schema)
            mark_schema_version(log_dir, prefix)
            return out
        except Exception:
            return _empty_df(schema)

    # Find most recent file
    pattern = re.compile(rf"^{re.escape(prefix)}_\d{{4}}-\d{{2}}-\d{{2}}\.csv$")
    files = [
        os.path.join(log_dir, f)
        for f in os.listdir(log_dir)
        if pattern.match(f)
    ] if os.path.isdir(log_dir) else []

    if not files:
        return _empty_df(schema)

    latest = max(files, key=os.path.getmtime)
    try:
        df = pd.read_csv(latest)
        out = normalize(df, schema)
        mark_schema_version(log_dir, prefix)
        return out
    except Exception:
        return _empty_df(schema)


def save_daily(df: pd.DataFrame, log_dir: str, prefix: str, backup_dir: str | None = None) -> None:
    """Write a DataFrame to today's CSV file."""
    ensure_log_dir(log_dir)
    path = daily_path(log_dir, prefix)
    _write_daily_dataset(df, path, prefix)

    if backup_dir and os.path.realpath(backup_dir) != os.path.realpath(log_dir):
        try:
            ensure_log_dir(backup_dir)
            _write_daily_dataset(df, daily_path(backup_dir, prefix), prefix)
        except OSError as exc:
            logger.warning("Could not mirror %s backup to %s: %s", prefix, backup_dir, exc)
