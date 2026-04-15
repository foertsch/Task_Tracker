"""Routes for the 3/3/3 daily planner — HTMX endpoints."""

from __future__ import annotations

from datetime import date

import pandas as pd
from flask import Blueprint, current_app, render_template, request

from models.daily_plan import (
    DEFAULT_FOCUS_HOURS,
    DEFAULT_ROLLOVER_HOUR,
    DailyPlanStore,
    SLOT_FOCUS,
    SLOT_MAINTENANCE,
    SLOT_SHORT,
    SLOT_TYPES,
    resolve_target_date,
)
from models.tasks import TIME_SENSITIVE, TaskStore

daily_plan_bp = Blueprint("daily_plan", __name__)

# Hard caps so URL-tampered counts can't explode the drawer
MAX_SLOTS_PER_SECTION = 10


def _get_plan_store() -> DailyPlanStore:
    return DailyPlanStore(
        current_app.config["LOG_DIR"],
        backup_dir=current_app.config.get("BACKUP_DIR"),
    )


def _get_task_store() -> TaskStore:
    return TaskStore(
        current_app.config["LOG_DIR"],
        backup_dir=current_app.config.get("BACKUP_DIR"),
    )


def _int_arg(name: str, default: int, *, min_val: int = 0, max_val: int = MAX_SLOTS_PER_SECTION) -> int:
    """Parse an int query/form param with clamping."""
    raw = request.values.get(name, "")
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, val))


def _parse_target_date() -> date:
    """Resolve target date: explicit ?date=YYYY-MM-DD, else rollover-aware today/tomorrow."""
    raw = request.values.get("date", "").strip()
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            pass
    rollover = _int_arg("rollover_hour", DEFAULT_ROLLOVER_HOUR, min_val=0, max_val=23)
    return resolve_target_date(rollover_hour=rollover)


def _picker_options(task_store: TaskStore) -> list[dict]:
    """Flattened list of open tasks + subtasks for slot pickers."""
    tasks = task_store._active()
    if tasks.empty:
        return []

    open_tasks = tasks[~tasks["done"]].copy()
    options: list[dict] = []

    for _, row in open_tasks.sort_values(["annotation", "order"]).iterrows():
        task_id = int(row["id"])
        options.append({
            "kind": "task",
            "task_id": task_id,
            "subtask_id": None,
            "label": str(row["task"]),
            "annotation": str(row.get("annotation", "")),
            "display": f"{row['annotation']} · {row['task']}",
        })

    subtasks = task_store.subtasks
    if not subtasks.empty:
        open_subs = subtasks[~subtasks["done"]]
        for _, sub in open_subs.iterrows():
            parent = tasks[tasks["id"] == int(sub["parent_id"])]
            if parent.empty:
                continue
            parent_row = parent.iloc[0]
            options.append({
                "kind": "subtask",
                "task_id": int(parent_row["id"]),
                "subtask_id": int(sub["sub_id"]),
                "label": str(sub["title"]),
                "annotation": str(parent_row.get("annotation", "")),
                "display": f"{parent_row['task']} › {sub['title']}",
            })

    return options


def _enrich_links(row: dict, task_store: TaskStore) -> dict:
    """Add annotation + parent_task fields based on linked task_id/subtask_id."""
    task_id = row.get("task_id")
    subtask_id = row.get("subtask_id")
    annotation = ""
    parent_task = ""
    if subtask_id is not None:
        subs = task_store.subtasks
        sub_rows = subs[subs["sub_id"] == int(subtask_id)] if not subs.empty else subs
        if not sub_rows.empty:
            parent_id = int(sub_rows.iloc[0]["parent_id"])
            tasks = task_store.tasks
            parent = tasks[tasks["id"] == parent_id]
            if not parent.empty:
                parent_task = str(parent.iloc[0]["task"])
                annotation = str(parent.iloc[0].get("annotation", "") or "")
            if not row.get("text"):
                row["text"] = str(sub_rows.iloc[0].get("title", "") or "")
    elif task_id is not None:
        tasks = task_store.tasks
        t = tasks[tasks["id"] == int(task_id)]
        if not t.empty:
            annotation = str(t.iloc[0].get("annotation", "") or "")
            if not row.get("text"):
                row["text"] = str(t.iloc[0].get("task", "") or "")
    row["annotation"] = annotation
    row["parent_task"] = parent_task
    return row


def _build_slot_rows(
    plan_df: pd.DataFrame,
    slot_type: str,
    count: int,
    prefill_texts: list[dict] | None = None,
    task_store: TaskStore | None = None,
) -> list[dict]:
    """Build `count` slot dicts for rendering, merging existing plan rows + prefill."""
    rows: list[dict] = []
    existing_by_idx: dict[int, pd.Series] = {}
    if not plan_df.empty:
        slice_df = plan_df[plan_df["slot_type"] == slot_type]
        for _, row in slice_df.iterrows():
            existing_by_idx[int(row["slot_index"])] = row

    prefill_texts = prefill_texts or []

    for i in range(count):
        prior = existing_by_idx.get(i)
        if prior is not None:
            row = {
                "slot_type": slot_type,
                "slot_index": i,
                "text": str(prior.get("text", "") or ""),
                "goal": str(prior.get("goal", "") or ""),
                "hours_target": int(prior["hours_target"]) if pd.notna(prior.get("hours_target")) else DEFAULT_FOCUS_HOURS,
                "task_id": int(prior["task_id"]) if pd.notna(prior.get("task_id")) else None,
                "subtask_id": int(prior["subtask_id"]) if pd.notna(prior.get("subtask_id")) else None,
                "done": bool(prior.get("done", False)),
                "is_prefill": False,
            }
        else:
            prefill = prefill_texts[i] if i < len(prefill_texts) else None
            row = {
                "slot_type": slot_type,
                "slot_index": i,
                "text": str(prefill["text"]) if prefill else "",
                "goal": str(prefill.get("goal", "")) if prefill else "",
                "hours_target": int(prefill.get("hours_target", DEFAULT_FOCUS_HOURS)) if prefill else DEFAULT_FOCUS_HOURS,
                "task_id": prefill["task_id"] if prefill else None,
                "subtask_id": prefill["subtask_id"] if prefill else None,
                "done": False,
                "is_prefill": bool(prefill),
            }
        if task_store is not None:
            _enrich_links(row, task_store)
        else:
            row.setdefault("annotation", "")
            row.setdefault("parent_task", "")
        rows.append(row)
    return rows


# ── Endpoints ────────────────────────────────


def _render_drawer(
    target: date,
    counts: dict[str, int],
    plan_df: pd.DataFrame | None = None,
    extra_rows: dict[str, list[dict]] | None = None,
) -> str:
    """Render the drawer for a target date.

    `extra_rows`, when given, merges additional row dicts into empty slots per section
    (used by the populate-from-yesterday flow without persisting yet).
    """
    plan_store = _get_plan_store()
    task_store = _get_task_store()
    if plan_df is None:
        plan_df = plan_store.load(target)
    extra_rows = extra_rows or {SLOT_FOCUS: [], SLOT_SHORT: [], SLOT_MAINTENANCE: []}

    # Quick probe: does a prior plan with any undone item exist within lookback?
    prior_preview = plan_store.unchecked_prior_plan(target)
    has_prior = any(prior_preview.get(t) for t in SLOT_TYPES)

    ctx = {
        "target_date": target,
        "target_date_str": target.isoformat(),
        "is_tomorrow": target > date.today(),
        "counts": counts,
        "has_existing": not plan_df.empty,
        "has_prior": has_prior,
        "focus_rows": _build_slot_rows(plan_df, SLOT_FOCUS, counts[SLOT_FOCUS], extra_rows.get(SLOT_FOCUS, []), task_store),
        "short_rows": _build_slot_rows(plan_df, SLOT_SHORT, counts[SLOT_SHORT], extra_rows.get(SLOT_SHORT, []), task_store),
        "maintenance_rows": _build_slot_rows(plan_df, SLOT_MAINTENANCE, counts[SLOT_MAINTENANCE], extra_rows.get(SLOT_MAINTENANCE, []), task_store),
        "picker_options": _picker_options(task_store),
        "default_focus_hours": DEFAULT_FOCUS_HOURS,
    }
    return render_template("partials/daily_plan_drawer.html", **ctx)


def _parse_counts() -> dict[str, int]:
    return {
        SLOT_FOCUS: _int_arg("focus_count", 1, min_val=1),
        SLOT_SHORT: _int_arg("short_count", 3),
        SLOT_MAINTENANCE: _int_arg("maintenance_count", 3),
    }


@daily_plan_bp.route("/daily-plan/drawer", methods=["GET"])
def drawer():
    """Return the drawer HTML partial. No automatic prefill — user must click populate button."""
    return _render_drawer(_parse_target_date(), _parse_counts())


@daily_plan_bp.route("/daily-plan/populate-from-yesterday", methods=["POST"])
def populate_from_yesterday():
    """Return drawer pre-populated with unchecked slots from the most recent prior plan.

    Does NOT persist — the user must click Save (or let auto-save kick in) to commit.
    Fills empty slots only, leaving any already-filled slots alone.
    """
    plan_store = _get_plan_store()
    target = _parse_target_date()
    counts = _parse_counts()

    prior = plan_store.unchecked_prior_plan(target)
    return _render_drawer(target, counts, extra_rows=prior)


def _render_summary(target: date, oob: bool = False) -> str:
    plan_store = _get_plan_store()
    plan_df = plan_store.load(target)
    stats = plan_store.completion_summary(target)

    rows_by_type: dict[str, list[dict]] = {t: [] for t in SLOT_TYPES}
    if not plan_df.empty:
        for _, row in plan_df.sort_values(["slot_type", "slot_index"]).iterrows():
            rows_by_type[str(row["slot_type"])].append({
                "slot_type": str(row["slot_type"]),
                "slot_index": int(row["slot_index"]),
                "text": str(row.get("text", "") or ""),
                "goal": str(row.get("goal", "") or ""),
                "done": bool(row.get("done", False)),
            })

    return render_template(
        "partials/daily_plan_summary.html",
        target_date=target,
        is_tomorrow=target > date.today(),
        has_plan=not plan_df.empty,
        stats=stats,
        focus_rows=rows_by_type[SLOT_FOCUS],
        short_rows=rows_by_type[SLOT_SHORT],
        maintenance_rows=rows_by_type[SLOT_MAINTENANCE],
        oob=oob,
    )


@daily_plan_bp.route("/daily-plan/summary", methods=["GET"])
def summary():
    """Return the compact 'Today's 3/3/3' strip shown at top of page."""
    return _render_summary(_parse_target_date())


@daily_plan_bp.route("/daily-plan", methods=["POST"])
def save_plan():
    """Save (replace) the plan for the target date."""
    plan_store = _get_plan_store()
    target = _parse_target_date()

    slots: list[dict] = []
    for slot_type in SLOT_TYPES:
        count = MAX_SLOTS_PER_SECTION
        for i in range(count):
            prefix = f"{slot_type}_{i}_"
            text = request.form.get(f"{prefix}text", "").strip()
            task_id = request.form.get(f"{prefix}task_id", "").strip()
            subtask_id = request.form.get(f"{prefix}subtask_id", "").strip()
            goal = request.form.get(f"{prefix}goal", "").strip()
            hours = request.form.get(f"{prefix}hours", "").strip()

            # Skip slot entirely if fully empty (user didn't fill it in)
            if not text and not task_id and not subtask_id and not goal:
                continue

            slots.append({
                "slot_type": slot_type,
                "slot_index": i,
                "text": text,
                "task_id": task_id or None,
                "subtask_id": subtask_id or None,
                "goal": goal,
                "hours_target": int(hours) if hours.isdigit() else DEFAULT_FOCUS_HOURS,
            })

    plan_store.set_plan(target, slots)

    # After saving: re-render the drawer body (so the user sees the saved state),
    # and OOB-swap the top-of-page summary strip.
    drawer_html = drawer()
    summary_html = _render_summary(target, oob=True)
    return drawer_html + summary_html


@daily_plan_bp.route("/daily-plan/toggle/<slot_type>/<int:slot_index>", methods=["POST"])
def toggle(slot_type: str, slot_index: int):
    """Toggle a slot's done state; cascade to linked task/subtask if present."""
    if slot_type not in SLOT_TYPES:
        return "", 400

    plan_store = _get_plan_store()
    target = _parse_target_date()

    df = plan_store.load(target)
    slot_row = df[(df["slot_type"] == slot_type) & (df["slot_index"].astype("Int64") == slot_index)]
    if slot_row.empty:
        return "", 404

    new_done = plan_store.toggle_slot(target, slot_type, slot_index)
    if new_done is None:
        return "", 404

    row = slot_row.iloc[0]
    task_id = int(row["task_id"]) if pd.notna(row["task_id"]) else None
    subtask_id = int(row["subtask_id"]) if pd.notna(row["subtask_id"]) else None

    # Cascade completion to linked task/subtask — only when checking done, to avoid
    # accidentally un-completing a task that was done earlier via another path
    if new_done:
        task_store = _get_task_store()
        if subtask_id is not None:
            sub = task_store.subtasks[task_store.subtasks["sub_id"] == subtask_id]
            if not sub.empty and not bool(sub.iloc[0]["done"]):
                task_store.toggle_subtask(subtask_id)
        elif task_id is not None:
            task = task_store.get_task(task_id)
            if task is not None and not bool(task.get("done", False)):
                task_store.toggle_task(task_id)

    return _render_summary(target)
