"""Bring! shopping list integration routes."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime

from flask import Blueprint, current_app, render_template, request, session

from config import SCRIPT_DIR

bring_bp = Blueprint("bring", __name__)


def _run_bring_sync(
    action: str,
    items_file: str | None = None,
    extra_args: list[str] | None = None,
) -> dict:
    """Run bring_sync.py with the given action and return parsed JSON result."""
    script = os.path.join(SCRIPT_DIR, "bring_sync.py")
    cmd = ["python3", script, action]

    if extra_args:
        cmd.extend(extra_args)
    elif items_file:
        cmd.append(items_file)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return json.loads(result.stdout)
    except (json.JSONDecodeError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        return {"error": str(e)}


def _get_state() -> dict:
    """Get Bring! state from Flask session."""
    return session.get("bring_state", {
        "items": [],
        "completed": [],
        "list_name": "",
        "list_uuid": "",
        "available_lists": [],
        "local_additions": [],
        "status": "Not synced",
    })


def _set_state(state: dict):
    """Save Bring! state to Flask session."""
    session["bring_state"] = state


def _render_bring_section(state: dict | None = None):
    if state is None:
        state = _get_state()
    return render_template("partials/bring_section.html",
                           bring_items=state["items"],
                           bring_completed=state["completed"],
                           bring_list_name=state["list_name"],
                           bring_list_uuid=state["list_uuid"],
                           bring_available_lists=state["available_lists"],
                           bring_local_additions=state["local_additions"],
                           bring_status=state["status"])


@bring_bp.route("/bring/section")
def bring_section():
    return _render_bring_section()


@bring_bp.route("/bring/refresh", methods=["POST"])
def bring_refresh():
    state = _get_state()
    state["status"] = "Syncing..."

    result = _run_bring_sync("pull")

    if "error" in result:
        state["status"] = "Sync failed"
        _set_state(state)
        return _render_bring_section(state)

    state["items"] = result.get("items", [])
    state["completed"] = result.get("completed", [])
    state["list_name"] = result.get("list_name", "")
    state["list_uuid"] = result.get("list_uuid", "")
    state["local_additions"] = []
    state["status"] = f"Synced at {datetime.now().strftime('%H:%M')}"

    # Also fetch available lists
    lists_result = _run_bring_sync("lists")
    if "lists" in lists_result:
        state["available_lists"] = lists_result["lists"]

    _set_state(state)
    return _render_bring_section(state)


@bring_bp.route("/bring/add", methods=["POST"])
def bring_add_item():
    item_name = request.form.get("item", "").strip()
    if not item_name:
        return _render_bring_section()

    state = _get_state()
    state["items"].append({"name": item_name, "spec": "", "status": "to_buy", "local": True})
    state["local_additions"].append(item_name)
    state["status"] = f"{len(state['local_additions'])} item(s) pending push"
    _set_state(state)
    return _render_bring_section(state)


@bring_bp.route("/bring/push", methods=["POST"])
def bring_push():
    state = _get_state()
    if not state["local_additions"]:
        return _render_bring_section(state)

    state["status"] = "Pushing..."

    # Write items to temp file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, dir=SCRIPT_DIR) as f:
        f.write("\n".join(state["local_additions"]))
        temp_path = f.name

    try:
        result = _run_bring_sync("push", temp_path)
    finally:
        os.unlink(temp_path)

    if "error" in result:
        state["status"] = "Push failed"
    else:
        count = result.get("count", len(state["local_additions"]))
        state["local_additions"] = []
        state["status"] = f"Pushed {count} items at {datetime.now().strftime('%H:%M')}"

    _set_state(state)
    return _render_bring_section(state)


@bring_bp.route("/bring/complete", methods=["POST"])
def bring_complete_item():
    item_name = request.form.get("item_name", "").strip()
    if not item_name:
        return _render_bring_section()

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, dir=SCRIPT_DIR) as f:
        f.write(item_name)
        temp_path = f.name

    try:
        result = _run_bring_sync("complete", temp_path)
    finally:
        os.unlink(temp_path)

    state = _get_state()
    if "error" not in result:
        state["items"] = [i for i in state["items"] if i["name"] != item_name]
        state["completed"].append({"name": item_name, "spec": "", "status": "completed"})
    _set_state(state)
    return _render_bring_section(state)


@bring_bp.route("/bring/remove", methods=["POST"])
def bring_remove_item():
    item_name = request.form.get("item_name", "").strip()
    if not item_name:
        return _render_bring_section()

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, dir=SCRIPT_DIR) as f:
        f.write(item_name)
        temp_path = f.name

    try:
        result = _run_bring_sync("remove", temp_path)
    finally:
        os.unlink(temp_path)

    state = _get_state()
    if "error" not in result:
        state["items"] = [i for i in state["items"] if i["name"] != item_name]
        state["completed"] = [i for i in state["completed"] if i["name"] != item_name]
    _set_state(state)
    return _render_bring_section(state)


@bring_bp.route("/bring/set-list", methods=["POST"])
def bring_set_list():
    new_uuid = request.form.get("list_uuid", "")
    new_name = request.form.get("list_name", "")

    result = _run_bring_sync("set_list", extra_args=[new_uuid, new_name])

    state = _get_state()
    if result.get("success"):
        state["list_name"] = new_name
        state["list_uuid"] = new_uuid
        state["status"] = "Switching list..."

        # Auto-refresh
        pull_result = _run_bring_sync("pull")
        if "items" in pull_result:
            state["items"] = pull_result["items"]
            state["completed"] = pull_result["completed"]
            state["local_additions"] = []
            state["status"] = f"Synced at {datetime.now().strftime('%H:%M')}"

    _set_state(state)
    return _render_bring_section(state)
