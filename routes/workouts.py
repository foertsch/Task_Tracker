"""Workout routes — HTMX endpoints for workout CRUD."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
from flask import Blueprint, current_app, render_template, request

from models.workouts import WorkoutStore, calculate_calories

workouts_bp = Blueprint("workouts", __name__)

WORKOUT_TYPES = ["Home workout", "Gym workout", "Basketball"]
HOME_EXERCISES = ["Pushups", "Situps", "Calf raises", "Biceps curl", "Squats"]
GYM_EXERCISES = ["Pull ups", "Rowing"]


def _get_store() -> WorkoutStore:
    return WorkoutStore(current_app.config["LOG_DIR"], backup_dir=current_app.config.get("BACKUP_DIR"))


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
            "distance_km": float(row["distance_km"]) if pd.notna(row["distance_km"]) else None,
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
    return render_template(
        "partials/workout_section.html",
        workout_form_values=_default_form_values(),
        workout_form_error="",
        **_workout_context(store),
    )


def _workout_context(store: WorkoutStore | None = None) -> dict:
    """Build shared workout template context."""
    if store is None:
        store = _get_store()

    expanded_ids = _parse_expanded()
    today = _workout_dicts(store, store.get_today(), expanded_ids)
    completed = _workout_dicts(store, store.get_completed_today(), expanded_ids)
    return {
        "today_workouts": today,
        "completed_workouts": completed,
        "workout_types": WORKOUT_TYPES,
        "home_exercises": HOME_EXERCISES,
        "gym_exercises": GYM_EXERCISES,
        "workout_chart_version": int(datetime.now().timestamp()),
    }


def _render_workout_chart_panel(store: WorkoutStore | None = None, oob: bool = False):
    """Render the workout chart panel."""
    return render_template("partials/workout_chart_panel.html", oob=oob, **_workout_context(store))


def _render_workout_lists_panel(store: WorkoutStore | None = None, oob: bool = False):
    """Render the workout lists panel."""
    return render_template("partials/workout_lists_panel.html", oob=oob, **_workout_context(store))


def _default_form_values() -> dict:
    """Default workout form state."""
    return {
        "workout_type": "Home workout",
        "exercise": HOME_EXERCISES[0],
        "reps": "10",
        "set_count": "3",
        "duration": "30",
        "distance_km": "2.0",
        "notes": "",
    }


def _render_workout_form_panel(
    form_values: dict | None = None,
    error: str = "",
    oob: bool = False,
):
    """Render the workout form panel."""
    merged_values = _default_form_values()
    if form_values:
        merged_values.update(form_values)
    return render_template(
        "partials/workout_form_panel.html",
        oob=oob,
        workout_types=WORKOUT_TYPES,
        home_exercises=HOME_EXERCISES,
        gym_exercises=GYM_EXERCISES,
        workout_form_values=merged_values,
        workout_form_error=error,
    )


def _render_workout_update(
    store: WorkoutStore | None = None,
    form_values: dict | None = None,
    form_error: str = "",
):
    """Render local workout updates plus out-of-band refreshes."""
    return (
        _render_workout_form_panel(form_values, form_error)
        + _render_workout_lists_panel(store, oob=True)
        + _render_workout_chart_panel(store, oob=True)
        + _render_workout_form_panel(form_values, form_error, oob=True)
    )


def _parse_positive_int(raw_value: str, field_name: str) -> tuple[int | None, str]:
    """Parse a positive integer field from the workout form."""
    raw_value = (raw_value or "").strip()
    if not raw_value:
        return None, f"{field_name} is required."
    try:
        value = int(raw_value)
    except ValueError:
        return None, f"{field_name} must be a whole number."
    if value < 1:
        return None, f"{field_name} must be at least 1."
    return value, ""


def _parse_positive_float(raw_value: str, field_name: str) -> tuple[float | None, str]:
    """Parse a positive float field from the workout form."""
    raw_value = (raw_value or "").strip()
    if not raw_value:
        return None, f"{field_name} is required."
    try:
        value = float(raw_value)
    except ValueError:
        return None, f"{field_name} must be a number."
    if value <= 0:
        return None, f"{field_name} must be greater than 0."
    return round(value, 3), ""


def _parse_workout_form() -> tuple[dict, str]:
    """Validate and normalize workout form input."""
    form_values = {
        "workout_type": request.form.get("workout_type", "Home workout").strip() or "Home workout",
        "exercise": request.form.get("exercise", "").strip(),
        "reps": request.form.get("reps", "").strip(),
        "set_count": request.form.get("set_count", "").strip(),
        "duration": request.form.get("duration", "").strip(),
        "distance_km": request.form.get("distance_km", "").strip(),
        "notes": request.form.get("notes", "").strip(),
    }

    workout_type = form_values["workout_type"]
    if workout_type not in WORKOUT_TYPES:
        return form_values, "Please choose a supported workout type."

    if workout_type == "Home workout":
        if not form_values["exercise"]:
            return form_values, "Please choose an exercise for a home workout."

        reps, error = _parse_positive_int(form_values["reps"], "Repetitions per set")
        if error:
            return form_values, error

        set_count, error = _parse_positive_int(form_values["set_count"], "Number of sets")
        if error:
            return form_values, error

        return {
            "workout_type": workout_type,
            "exercise": form_values["exercise"],
            "reps": reps,
            "set_count": set_count,
            "duration": None,
            "distance_km": None,
            "notes": form_values["notes"],
        }, ""

    if workout_type == "Gym workout":
        if form_values["exercise"] not in GYM_EXERCISES:
            return form_values, "Please choose a gym exercise."

        if form_values["exercise"] == "Pull ups":
            reps, error = _parse_positive_int(form_values["reps"], "Repetitions per set")
            if error:
                return form_values, error

            set_count, error = _parse_positive_int(form_values["set_count"], "Number of sets")
            if error:
                return form_values, error

            return {
                "workout_type": workout_type,
                "exercise": form_values["exercise"],
                "reps": reps,
                "set_count": set_count,
                "duration": None,
                "distance_km": None,
                "notes": form_values["notes"],
            }, ""

        distance_km, error = _parse_positive_float(form_values["distance_km"], "Distance rowed")
        if error:
            return form_values, error

        return {
            "workout_type": workout_type,
            "exercise": form_values["exercise"],
            "reps": None,
            "set_count": 0,
            "duration": None,
            "distance_km": distance_km,
            "notes": form_values["notes"],
        }, ""

    duration, error = _parse_positive_int(form_values["duration"], "Duration")
    if error:
        return form_values, error

    return {
        "workout_type": workout_type,
        "exercise": "",
        "reps": None,
        "set_count": 0,
        "duration": duration,
        "distance_km": None,
        "notes": form_values["notes"],
    }, ""


@workouts_bp.route("/workouts/section")
def workout_section():
    return _render_workout_section()


@workouts_bp.route("/workouts", methods=["POST"])
def add_workout():
    store = _get_store()
    form_data, error = _parse_workout_form()
    if error:
        return _render_workout_form_panel(form_data, error)

    result = store.add_workout(
        form_data["workout_type"],
        form_data["exercise"],
        form_data["reps"],
        form_data["set_count"],
        form_data["duration"],
        form_data["distance_km"],
        form_data["notes"],
    )
    if result is None:
        return _render_workout_form_panel(form_data, "That workout was just added already.")
    return _render_workout_update(store, _default_form_values(), "")


@workouts_bp.route("/workouts/<int:workout_id>/toggle", methods=["POST"])
def toggle_workout(workout_id):
    store = _get_store()
    store.toggle_workout(workout_id)
    return _render_workout_update(store)


@workouts_bp.route("/workouts/<int:workout_id>", methods=["DELETE"])
def delete_workout(workout_id):
    store = _get_store()
    store.delete_workout(workout_id)
    return _render_workout_update(store)


@workouts_bp.route("/workout-sets/<int:set_id>/toggle", methods=["POST"])
def toggle_workout_set(set_id):
    store = _get_store()
    store.toggle_workout_set(set_id)
    return _render_workout_update(store)


@workouts_bp.route("/workout-sets/<int:set_id>", methods=["DELETE"])
def delete_workout_set(set_id):
    store = _get_store()
    store.delete_workout_set(set_id)
    return _render_workout_update(store)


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
