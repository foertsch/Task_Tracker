"""Workout routes — HTMX endpoints for workout CRUD."""

from __future__ import annotations

import pandas as pd
from flask import Blueprint, current_app, render_template, request

from models.workouts import WorkoutStore, calculate_calories

workouts_bp = Blueprint("workouts", __name__)

WORKOUT_TYPES = ["Home workout", "Gym workout", "Basketball"]
HOME_EXERCISES = ["Pushups", "Situps", "Calf raises", "Biceps curl", "Squats"]


def _get_store() -> WorkoutStore:
    return WorkoutStore(current_app.config["LOG_DIR"])


def _workout_dicts(store: WorkoutStore, df: pd.DataFrame, expanded_ids: set) -> list:
    """Convert workout DataFrame to template-friendly dicts."""
    result = []
    for _, row in df.iterrows():
        wid = int(row["workout_id"])
        sets = store.get_sets_for(wid)
        is_expanded = wid in expanded_ids

        d = {
            "workout_id": wid,
            "workout_type": row["workout_type"],
            "notes": row["notes"] if pd.notna(row["notes"]) else "",
            "exercise": row["exercise"] if pd.notna(row["exercise"]) else "",
            "repetitions": int(row["repetitions"]) if pd.notna(row["repetitions"]) else None,
            "set_count": int(row["set_count"]) if pd.notna(row["set_count"]) else 0,
            "duration_minutes": int(row["duration_minutes"]) if pd.notna(row["duration_minutes"]) else None,
            "calories": float(row["calories"]) if pd.notna(row["calories"]) else None,
            "done": bool(row["done"]),
            "expanded": is_expanded,
            "sets": sets.to_dict("records") if is_expanded else [],
        }
        result.append(d)
    return result


def _parse_expanded() -> set:
    raw = request.cookies.get("expanded_workouts", "")
    if not raw:
        return set()
    try:
        return {int(x) for x in raw.split(",") if x.strip()}
    except ValueError:
        return set()


def _render_workout_section(store: WorkoutStore | None = None):
    if store is None:
        store = _get_store()

    expanded_ids = _parse_expanded()
    today = _workout_dicts(store, store.get_today(), expanded_ids)
    completed = _workout_dicts(store, store.get_completed_today(), expanded_ids)

    return render_template(
        "partials/workout_section.html",
        today_workouts=today,
        completed_workouts=completed,
        workout_types=WORKOUT_TYPES,
        home_exercises=HOME_EXERCISES,
    )


@workouts_bp.route("/workouts/section")
def workout_section():
    return _render_workout_section()


@workouts_bp.route("/workouts", methods=["POST"])
def add_workout():
    store = _get_store()
    workout_type = request.form.get("workout_type", "Home workout")
    exercise = request.form.get("exercise", "")
    reps = request.form.get("reps")
    set_count = request.form.get("set_count")
    duration = request.form.get("duration")
    notes = request.form.get("notes", "")

    reps = int(reps) if reps else None
    set_count = int(set_count) if set_count else 0
    duration = int(duration) if duration else None

    store.add_workout(workout_type, exercise, reps, set_count, duration, notes)
    return _render_workout_section(store)


@workouts_bp.route("/workouts/<int:workout_id>/toggle", methods=["POST"])
def toggle_workout(workout_id):
    store = _get_store()
    store.toggle_workout(workout_id)
    return _render_workout_section(store)


@workouts_bp.route("/workouts/<int:workout_id>", methods=["DELETE"])
def delete_workout(workout_id):
    store = _get_store()
    store.delete_workout(workout_id)
    return _render_workout_section(store)


@workouts_bp.route("/workout-sets/<int:set_id>/toggle", methods=["POST"])
def toggle_workout_set(set_id):
    store = _get_store()
    store.toggle_workout_set(set_id)
    return _render_workout_section(store)


@workouts_bp.route("/workout-sets/<int:set_id>", methods=["DELETE"])
def delete_workout_set(set_id):
    store = _get_store()
    store.delete_workout_set(set_id)
    return _render_workout_section(store)


@workouts_bp.route("/workouts/<int:workout_id>/sets")
def get_workout_sets(workout_id):
    """Expand/collapse workout sets."""
    expanded = request.args.get("expanded", "true") == "true"
    expanded_ids = _parse_expanded()

    if expanded:
        expanded_ids.add(workout_id)
    else:
        expanded_ids.discard(workout_id)

    store = _get_store()
    sets = store.get_sets_for(workout_id)

    from flask import make_response
    if expanded:
        html = render_template(
            "partials/workout_sets.html",
            workout_id=workout_id,
            sets=sets.to_dict("records"),
        )
    else:
        html = ""

    resp = make_response(html)
    resp.set_cookie("expanded_workouts", ",".join(str(i) for i in expanded_ids), path="/")
    return resp
