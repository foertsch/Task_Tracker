"""Task routes — HTMX endpoints for task, shortlist, and subtask CRUD."""

from __future__ import annotations

from datetime import date

import pandas as pd
from flask import Blueprint, current_app, render_template, request

from models.tasks import ANNOTATION_ORDER, TIME_SENSITIVE, TaskStore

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
        ].sort_values("done", ascending=True)

        total_count = len(filtered)
        show_all = tid in show_all_ids
        if not show_all and total_count > 5:
            display_subs = filtered.head(5)
        else:
            display_subs = filtered

        is_expanded = tid in expanded_ids
        due_date_label, is_overdue = _due_date_badge(row)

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
            "due_date": row["due_date"],
            "due_date_label": due_date_label,
            "is_overdue": is_overdue,
            "recurrence": row["recurrence"],
            "recurrence_label": _recurrence_label(row.get("recurrence", "none")),
            "card_id": f"task-card-default-{tid}",
            "oob": False,
        }
        result.append(task_dict)
    return result


def _due_date_badge(row: pd.Series) -> tuple[str, bool]:
    """Return a compact due-date label and overdue flag for template badges."""
    raw_due = row.get("due_date", "")
    if pd.isna(raw_due):
        return "", False

    raw_due = str(raw_due).strip()
    if not raw_due:
        return "", False

    try:
        due = date.fromisoformat(raw_due)
    except ValueError:
        return str(raw_due), False

    today = date.today()
    if due < today and not bool(row.get("done", False)):
        return "Overdue", True
    if due == today:
        return "Today", False
    if due == today.fromordinal(today.toordinal() + 1):
        return "Tomorrow", False
    return f"{due.strftime('%b')} {due.day}", False


def _recurrence_label(value: str | None) -> str:
    """Format recurrence values for task card display."""
    normalized = (value or "none").strip()
    labels = {
        "none": "",
        "daily": "Daily",
        "every_two_days": "Every 2 Days",
        "weekly": "Weekly",
        "biweekly": "Bi-weekly",
        "monthly": "Monthly",
    }
    return labels.get(normalized, normalized.replace("_", " ").title())


def _relative_shortlist_label(ts: pd.Timestamp | None) -> str:
    """Format shortlist age with short relative text."""
    if ts is None or pd.isna(ts):
        return "Added today"

    today = pd.Timestamp.now().normalize()
    added_day = pd.Timestamp(ts).normalize()
    delta_days = int((today - added_day).days)

    if delta_days <= 0:
        return "Added today"
    if delta_days == 1:
        return "Added yesterday"
    return f"Added {delta_days} days ago"


def _shortlist_dicts(store: TaskStore) -> list:
    """Build template-ready shortlist rows."""
    rows = []
    for _, row in store.get_due_soon_time_sensitive_tasks().iterrows():
        bucket = row.get("shortlist_due_bucket", "")
        due_label = "Due today" if bucket == "today" else "Due tomorrow"
        recurrence_label = _recurrence_label(row.get("recurrence", "none"))
        meta = due_label if not recurrence_label else f"{due_label} · {recurrence_label}"
        rows.append(
            {
                "item_type": "task",
                "task_id": int(row["id"]),
                "title": row["task"],
                "meta": meta,
            }
        )

    for _, row in store.get_shortlisted_subtasks().iterrows():
        rows.append(
            {
                "item_type": "subtask",
                "sub_id": int(row["sub_id"]),
                "parent_id": int(row["parent_id"]),
                "title": row["title"],
                "meta": f'{row["parent_task"]} · {_relative_shortlist_label(row["shortlist_added_at"])}',
            }
        )
    return rows


def _parse_session_set(key: str) -> set:
    """Parse a comma-separated string from query/cookie into a set of ints."""
    raw = request.cookies.get(key, "")
    if not raw:
        return set()
    try:
        return {int(x) for x in raw.split(",") if x.strip()}
    except ValueError:
        return set()


def _calendar_state() -> tuple[int, str]:
    """Read persisted calendar UI state from query params or cookies."""
    if "days" in request.args:
        raw_days = request.args.get("days", "7")
    else:
        raw_days = request.cookies.get("calendar_days", "7")

    try:
        days = int(raw_days)
    except (TypeError, ValueError):
        days = 7

    if days not in (7, 28):
        days = 7

    if "date" in request.args:
        selected_date = request.args.get("date", "").strip()
    else:
        selected_date = request.cookies.get("calendar_date", "").strip()

    return days, selected_date


def _parse_iso_date(value: str) -> date | None:
    """Parse a YYYY-MM-DD date string from the request."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _calendar_task_df(store: TaskStore) -> pd.DataFrame:
    """Return the currently visible Time Sensitive task set for the calendar."""
    _, selected_date_str = _calendar_state()
    selected_date = _parse_iso_date(selected_date_str)
    if selected_date is None:
        return store.get_time_sensitive_undone()
    return store.get_tasks_for_date(selected_date)


def _calendar_context(
    store: TaskStore,
    expanded_ids: set,
    show_all_ids: set,
) -> dict:
    """Build template context for the calendar/time-sensitive section."""
    days, selected_date_str = _calendar_state()
    visible_df = _calendar_task_df(store)
    calendar_tasks = _task_dicts(store, visible_df, expanded_ids, show_all_ids)
    for task in calendar_tasks:
        task["card_id"] = f"task-card-calendar-{task['id']}"

    selected_date = _parse_iso_date(selected_date_str)
    selected_label = ""
    if selected_date is not None:
        selected_label = (
            "Today"
            if selected_date == date.today()
            else "Tomorrow"
            if selected_date == date.today().fromordinal(date.today().toordinal() + 1)
            else f"{selected_date.strftime('%A, %b')} {selected_date.day}"
        )

    return {
        "calendar_days": days,
        "calendar_entries": store.get_calendar_data(days),
        "calendar_selected_date": selected_date.isoformat() if selected_date else "",
        "calendar_selected_label": selected_label,
        "time_sensitive_tasks": calendar_tasks,
    }


def _task_sections_context(
    store: TaskStore | None = None,
    expanded_ids: set | None = None,
    show_all_ids: set | None = None,
) -> dict:
    """Build template context for the task sections partial."""
    if store is None:
        store = _get_store()

    if expanded_ids is None:
        expanded_ids = _parse_session_set("expanded_tasks")
    if show_all_ids is None:
        show_all_ids = _parse_session_set("show_all_subtasks")
    created_today_collapsed = request.cookies.get("created_today_collapsed", "false") == "true"

    undone = store.get_undone()
    created_today_df = store.get_created_today()
    created_today_df = created_today_df[created_today_df["annotation"] != TIME_SENSITIVE]
    completed_today_df = store.get_completed_today()

    undone_tasks = _task_dicts(store, undone, expanded_ids, show_all_ids)
    for task in undone_tasks:
        task["card_id"] = f"task-card-undone-{task['id']}"

    created_today = _task_dicts(store, created_today_df, expanded_ids, show_all_ids)
    for task in created_today:
        task["card_id"] = f"task-card-created-{task['id']}"

    completed_today = _task_dicts(store, completed_today_df, expanded_ids, show_all_ids)
    for task in completed_today:
        task["card_id"] = f"task-card-completed-{task['id']}"

    context = {
        "undone_tasks": undone_tasks,
        "created_today": created_today,
        "completed_today": completed_today,
        "created_today_collapsed": created_today_collapsed,
        "annotation_order": ANNOTATION_ORDER,
    }
    context.update(_calendar_context(store, expanded_ids, show_all_ids))
    return context


def _render_sections(store: TaskStore | None = None):
    """Render all task sections (undone, created today, completed today)."""
    return render_template("partials/task_sections.html", **_task_sections_context(store))


def _render_shortlist(store: TaskStore | None = None, oob: bool = False):
    """Render shortlist sidebar section."""
    if store is None:
        store = _get_store()

    return render_template(
        "partials/shortlist_section.html",
        shortlisted=_shortlist_dicts(store),
        oob=oob,
    )


def _render_calendar(
    store: TaskStore | None = None,
    oob: bool = False,
    expanded_ids: set | None = None,
    show_all_ids: set | None = None,
):
    """Render the calendar/time-sensitive section."""
    if store is None:
        store = _get_store()
    if expanded_ids is None:
        expanded_ids = _parse_session_set("expanded_tasks")
    if show_all_ids is None:
        show_all_ids = _parse_session_set("show_all_subtasks")

    return render_template(
        "partials/calendar_section.html",
        oob=oob,
        **_calendar_context(store, expanded_ids, show_all_ids),
    )


def _render_task_ui(store: TaskStore | None = None):
    """Render task sections plus out-of-band shortlist refresh."""
    if store is None:
        store = _get_store()
    return _render_sections(store) + _render_shortlist(store, oob=True)


def _visible_task_copies(
    store: TaskStore,
    task_id: int,
    expanded_ids: set | None = None,
    show_all_ids: set | None = None,
) -> list[dict]:
    """Build all visible copies of a task across sections."""
    if expanded_ids is None:
        expanded_ids = _parse_session_set("expanded_tasks")
    if show_all_ids is None:
        show_all_ids = _parse_session_set("show_all_subtasks")

    copies = []
    sections = [
        ("calendar", _calendar_task_df(store), False),
        ("undone", store.get_undone(), True),
        (
            "created",
            store.get_created_today()[store.get_created_today()["annotation"] != TIME_SENSITIVE],
            False,
        ),
        ("completed", store.get_completed_today(), False),
    ]

    for section, df, show_drag in sections:
        row_df = df[df["id"] == task_id]
        if row_df.empty:
            continue
        task_dict = _task_dicts(store, row_df, expanded_ids, show_all_ids)[0]
        task_dict["card_id"] = f"task-card-{section}-{task_id}"
        task_dict["oob"] = False
        task_dict["show_drag"] = show_drag
        copies.append(task_dict)

    return copies


def _render_task_copies(
    store: TaskStore,
    task_id: int,
    primary_card_id: str | None = None,
    expanded_ids: set | None = None,
    show_all_ids: set | None = None,
) -> str:
    """Render one task copy as the main response and siblings as OOB swaps."""
    copies = _visible_task_copies(store, task_id, expanded_ids=expanded_ids, show_all_ids=show_all_ids)
    if not copies:
        return ""

    primary = None
    for copy in copies:
        if copy["card_id"] == primary_card_id:
            primary = copy
            break
    if primary is None:
        primary = copies[0]

    parts = []
    for copy in copies:
        copy["oob"] = copy["card_id"] != primary["card_id"]
        parts.append(
            render_template(
                "partials/task_card.html",
                task=copy,
                show_drag=copy["show_drag"],
            )
        )
    return "".join(parts)


def _task_response_with_shortlist(
    store: TaskStore,
    task_id: int,
    primary_card_id: str | None = None,
    expanded_ids: set | None = None,
    show_all_ids: set | None = None,
) -> str:
    """Render targeted task-card updates plus shortlist sidebar refresh."""
    return _render_task_copies(
        store,
        task_id,
        primary_card_id=primary_card_id,
        expanded_ids=expanded_ids,
        show_all_ids=show_all_ids,
    ) + _render_shortlist(store, oob=True)


def _shortlist_response_with_task_copies(
    store: TaskStore,
    task_id: int,
    expanded_ids: set | None = None,
    show_all_ids: set | None = None,
) -> str:
    """Render shortlist as main response plus OOB task-card updates."""
    copies = _visible_task_copies(store, task_id, expanded_ids=expanded_ids, show_all_ids=show_all_ids)
    oob_cards = []
    for copy in copies:
        copy["oob"] = True
        oob_cards.append(
            render_template(
                "partials/task_card.html",
                task=copy,
                show_drag=copy["show_drag"],
            )
        )
    return _render_shortlist(store) + "".join(oob_cards)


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


@tasks_bp.route("/shortlist/section")
def shortlist_section():
    return _render_shortlist()


@tasks_bp.route("/calendar/section")
def calendar_section():
    store = _get_store()
    expanded_ids = _parse_session_set("expanded_tasks")
    show_all_ids = _parse_session_set("show_all_subtasks")
    html = _render_calendar(store, expanded_ids=expanded_ids, show_all_ids=show_all_ids)

    from flask import make_response

    resp = make_response(html)
    days, selected_date = _calendar_state()
    resp.set_cookie("calendar_days", str(days), path="/")
    resp.set_cookie("calendar_date", selected_date, path="/")
    return resp


# ── Task CRUD ────────────────────────────────────


@tasks_bp.route("/tasks", methods=["POST"])
def add_task():
    store = _get_store()
    text = request.form.get("task", "").strip()
    annotation = request.form.get("annotation", "Personal")
    due_date = request.form.get("due_date", "").strip()
    recurrence = request.form.get("recurrence", "none").strip() or "none"
    if annotation != TIME_SENSITIVE:
        due_date = ""
        recurrence = "none"
    store.add_task(text, annotation, due_date=due_date, recurrence=recurrence)
    return _render_task_ui(store)


@tasks_bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):
    store = _get_store()
    store.toggle_task(task_id)
    return _render_task_ui(store)


@tasks_bp.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    store = _get_store()
    store.delete_task(task_id)
    return _render_task_ui(store)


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

    store = _get_store()
    card_id = request.args.get("card_id")
    html = _task_response_with_shortlist(
        store,
        task_id,
        primary_card_id=card_id,
        expanded_ids=expanded_ids,
        show_all_ids=show_all_ids,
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
    card_id = request.form.get("card_id")
    if title:
        store.add_subtask(task_id, title)
    return _task_response_with_shortlist(store, task_id, primary_card_id=card_id)


@tasks_bp.route("/subtasks/<int:sub_id>/toggle", methods=["POST"])
def toggle_subtask(sub_id):
    store = _get_store()
    row = store.subtasks[store.subtasks["sub_id"] == sub_id]
    task_id = int(row.iloc[0]["parent_id"]) if not row.empty else None
    card_id = request.form.get("card_id")
    store.toggle_subtask(sub_id)
    if task_id is None:
        return _render_task_ui(store)
    if card_id:
        return _task_response_with_shortlist(store, task_id, primary_card_id=card_id)
    return _shortlist_response_with_task_copies(store, task_id)


@tasks_bp.route("/subtasks/<int:sub_id>", methods=["DELETE"])
def delete_subtask(sub_id):
    store = _get_store()
    row = store.subtasks[store.subtasks["sub_id"] == sub_id]
    task_id = int(row.iloc[0]["parent_id"]) if not row.empty else None
    card_id = request.values.get("card_id")
    store.delete_subtask(sub_id)
    if task_id is None:
        return _render_task_ui(store)
    return _task_response_with_shortlist(store, task_id, primary_card_id=card_id)


@tasks_bp.route("/subtasks/<int:sub_id>/shortlist", methods=["POST"])
def shortlist_subtask(sub_id):
    store = _get_store()
    row = store.subtasks[store.subtasks["sub_id"] == sub_id]
    task_id = int(row.iloc[0]["parent_id"]) if not row.empty else None
    card_id = request.form.get("card_id")
    store.shortlist_subtask(sub_id)
    if task_id is None:
        return _render_task_ui(store)
    return _task_response_with_shortlist(store, task_id, primary_card_id=card_id)


@tasks_bp.route("/subtasks/<int:sub_id>/shortlist", methods=["DELETE"])
def unshortlist_subtask(sub_id):
    store = _get_store()
    row = store.subtasks[store.subtasks["sub_id"] == sub_id]
    task_id = int(row.iloc[0]["parent_id"]) if not row.empty else None
    card_id = request.values.get("card_id")
    store.unshortlist_subtask(sub_id)
    if task_id is None:
        return _render_shortlist(store)
    if card_id:
        return _task_response_with_shortlist(store, task_id, primary_card_id=card_id)
    return _shortlist_response_with_task_copies(store, task_id)
