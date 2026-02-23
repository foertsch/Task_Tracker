"""Task routes — HTMX endpoints for task and subtask CRUD."""

from __future__ import annotations

from datetime import date

import pandas as pd
from flask import Blueprint, current_app, render_template, request

from models.tasks import ANNOTATION_ORDER, TaskStore

tasks_bp = Blueprint("tasks", __name__)


def _get_store() -> TaskStore:
    return TaskStore(current_app.config["LOG_DIR"])


def _task_dicts(store: TaskStore, df: pd.DataFrame, expanded_ids: set, show_all_ids: set) -> list:
    """Convert a DataFrame of tasks into template-friendly dicts with subtask info."""
    result = []
    for _, row in df.iterrows():
        tid = int(row["id"])
        all_subs = store.get_subtasks_for(tid)
        # Filter: only show subtasks from last 7 days or undone
        today = pd.Timestamp.now().normalize()
        week_ago = today - pd.Timedelta(days=7)
        filtered = all_subs[
            ~all_subs["done"] | (all_subs["created_at"] >= week_ago)
        ].sort_values("done", ascending=False)

        total_count = len(filtered)
        show_all = tid in show_all_ids
        if not show_all and total_count > 5:
            display_subs = filtered.head(5)
        else:
            display_subs = filtered

        is_expanded = tid in expanded_ids

        task_dict = {
            "id": tid,
            "task": row["task"],
            "annotation": row["annotation"],
            "order": int(row["order"]) if pd.notna(row["order"]) else 0,
            "done": bool(row["done"]),
            "created_at": row["created_at"],
            "completed_at": row["completed_at"],
            "subtask_count": total_count,
            "total_subtask_count": total_count,
            "expanded": is_expanded,
            "show_all_subtasks": show_all,
            "subtasks": display_subs.to_dict("records") if is_expanded else [],
        }
        result.append(task_dict)
    return result


def _parse_session_set(key: str) -> set:
    """Parse a comma-separated string from query/cookie into a set of ints."""
    raw = request.cookies.get(key, "")
    if not raw:
        return set()
    try:
        return {int(x) for x in raw.split(",") if x.strip()}
    except ValueError:
        return set()


def _render_sections(store: TaskStore | None = None):
    """Render all task sections (undone, created today, completed today)."""
    if store is None:
        store = _get_store()

    expanded_ids = _parse_session_set("expanded_tasks")
    show_all_ids = _parse_session_set("show_all_subtasks")
    created_today_collapsed = request.cookies.get("created_today_collapsed", "false") == "true"

    undone = store.get_undone()
    created_today_df = store.get_created_today()
    completed_today_df = store.get_completed_today()

    undone_tasks = _task_dicts(store, undone, expanded_ids, show_all_ids)
    created_today = _task_dicts(store, created_today_df, expanded_ids, show_all_ids)
    completed_today = _task_dicts(store, completed_today_df, expanded_ids, show_all_ids)

    return render_template(
        "partials/task_sections.html",
        undone_tasks=undone_tasks,
        created_today=created_today,
        completed_today=completed_today,
        created_today_collapsed=created_today_collapsed,
        annotation_order=ANNOTATION_ORDER,
    )


# ── Page routes ──────────────────────────────────


@tasks_bp.route("/")
def index():
    return render_template("index.html")


@tasks_bp.route("/tasks/sections")
def task_sections():
    return _render_sections()


@tasks_bp.route("/tasks/stats")
def task_stats():
    store = _get_store()
    created = len(store.get_created_today())
    completed = len(store.get_completed_today())
    return f'<span>Added today: {created}</span><span>Done today: {completed}</span>'


# ── Task CRUD ────────────────────────────────────


@tasks_bp.route("/tasks", methods=["POST"])
def add_task():
    store = _get_store()
    text = request.form.get("task", "").strip()
    annotation = request.form.get("annotation", "Personal")
    store.add_task(text, annotation)
    return _render_sections(store)


@tasks_bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):
    store = _get_store()
    store.toggle_task(task_id)
    return _render_sections(store)


@tasks_bp.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    store = _get_store()
    store.delete_task(task_id)
    return _render_sections(store)


@tasks_bp.route("/tasks/reorder", methods=["POST"])
def reorder_tasks():
    data = request.get_json()
    if not data:
        return "", 204
    store = _get_store()
    store.reorder_tasks(data.get("annotation", ""), data.get("ids", []))
    return "", 204


# ── Created today toggle ────────────────────────


@tasks_bp.route("/tasks/created-today")
def created_today_toggle():
    collapsed = request.args.get("collapsed", "false") == "true"
    store = _get_store()
    expanded_ids = _parse_session_set("expanded_tasks")
    show_all_ids = _parse_session_set("show_all_subtasks")

    html = ""
    if not collapsed:
        created_today_df = store.get_created_today()
        tasks = _task_dicts(store, created_today_df, expanded_ids, show_all_ids)
        html = render_template(
            "partials/task_list.html",
            tasks=tasks,
            annotation_order=ANNOTATION_ORDER,
        )
        html = f'<div class="task-columns-window">{html}</div>'

    from flask import make_response
    resp = make_response(html)
    resp.set_cookie("created_today_collapsed", "true" if collapsed else "false", path="/")
    return resp


# ── Subtask endpoints ────────────────────────────


@tasks_bp.route("/tasks/<int:task_id>/subtasks", methods=["GET"])
def get_subtasks(task_id):
    """Expand/collapse subtasks for a task — re-renders full task sections."""
    expanded = request.args.get("expanded", "true") == "true"
    show_all = request.args.get("show_all", "false") == "true"

    expanded_ids = _parse_session_set("expanded_tasks")
    show_all_ids = _parse_session_set("show_all_subtasks")

    if expanded:
        expanded_ids.add(task_id)
    else:
        expanded_ids.discard(task_id)

    if show_all:
        show_all_ids.add(task_id)
    else:
        show_all_ids.discard(task_id)

    # Re-render full sections so button icons update correctly
    store = _get_store()
    created_today_collapsed = request.cookies.get("created_today_collapsed", "false") == "true"

    undone = store.get_undone()
    created_today_df = store.get_created_today()
    completed_today_df = store.get_completed_today()

    undone_tasks = _task_dicts(store, undone, expanded_ids, show_all_ids)
    created_today = _task_dicts(store, created_today_df, expanded_ids, show_all_ids)
    completed_today = _task_dicts(store, completed_today_df, expanded_ids, show_all_ids)

    html = render_template(
        "partials/task_sections.html",
        undone_tasks=undone_tasks,
        created_today=created_today,
        completed_today=completed_today,
        created_today_collapsed=created_today_collapsed,
        annotation_order=ANNOTATION_ORDER,
    )

    from flask import make_response
    resp = make_response(html)
    resp.set_cookie("expanded_tasks", ",".join(str(i) for i in expanded_ids), path="/")
    resp.set_cookie("show_all_subtasks", ",".join(str(i) for i in show_all_ids), path="/")
    return resp


@tasks_bp.route("/tasks/<int:task_id>/subtasks", methods=["POST"])
def add_subtask(task_id):
    store = _get_store()
    title = request.form.get("title", "").strip()
    if title:
        store.add_subtask(task_id, title)
    return _render_sections(store)


@tasks_bp.route("/subtasks/<int:sub_id>/toggle", methods=["POST"])
def toggle_subtask(sub_id):
    store = _get_store()
    store.toggle_subtask(sub_id)
    return _render_sections(store)


@tasks_bp.route("/subtasks/<int:sub_id>", methods=["DELETE"])
def delete_subtask(sub_id):
    store = _get_store()
    store.delete_subtask(sub_id)
    return _render_sections(store)
