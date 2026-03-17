"""Analytics routes — chart image endpoints."""

from __future__ import annotations

import io
import os
import re
from datetime import date, timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from flask import Blueprint, current_app, request, send_file
from scipy.interpolate import make_interp_spline

from models.csv_store import (
    SUBTASK_COLUMNS,
    TASK_COLUMNS,
    WORKOUT_COLUMNS,
    normalize,
)

analytics_bp = Blueprint("analytics", __name__)


def _load_all_logs(log_dir: str, prefix: str, schema: dict) -> pd.DataFrame:
    """Load and concatenate all daily CSV files for a given prefix."""
    if not os.path.isdir(log_dir):
        return normalize(None, schema)

    pattern = re.compile(rf"^{re.escape(prefix)}_(\d{{4}}-\d{{2}}-\d{{2}})\.csv$")
    frames = []
    for fname in os.listdir(log_dir):
        m = pattern.match(fname)
        if m:
            try:
                df = pd.read_csv(os.path.join(log_dir, fname))
                df = normalize(df, schema)
                frames.append(df)
            except Exception:
                continue

    if not frames:
        return normalize(None, schema)
    return pd.concat(frames, ignore_index=True)


def _parse_date_range(range_str: str) -> tuple:
    """Parse a time range string into (start_date, end_date)."""
    end = date.today()
    if range_str == "2weeks":
        start = end - timedelta(days=14)
    elif range_str == "2months":
        start = end - timedelta(days=60)
    elif range_str == "3months":
        start = end - timedelta(days=90)
    elif range_str == "6months":
        start = end - timedelta(days=180)
    elif range_str == "all":
        start = date(2020, 1, 1)
    else:
        start = end - timedelta(days=14)
    return start, end


def _get_theme_colors(dark: bool) -> dict:
    if dark:
        return {
            "bg": "#121212",
            "panel": "#121212",
            "text": "#e4e4e4",
            "grid_major": "#2a2a2a",
            "grid_minor": "#242424",
            "added": "#4ecdc4",
            "completed": "#ff6b9d",
        }
    return {
        "bg": "#f7f7f7",
        "panel": "#f7f7f7",
        "text": "#1f1f1f",
        "grid_major": "#dcdcdc",
        "grid_minor": "#ededed",
        "added": "#2ecc71",
        "completed": "#e74c3c",
    }


@analytics_bp.route("/analytics/task-history")
def task_history():
    log_dir = current_app.config["LOG_DIR"]
    range_str = request.args.get("range", "2weeks")
    dark = request.cookies.get("darkMode", "true") == "true"
    colors = _get_theme_colors(dark)
    start, end = _parse_date_range(range_str)

    all_tasks = _load_all_logs(log_dir, "tasks", TASK_COLUMNS)
    all_subtasks = _load_all_logs(log_dir, "subtasks", SUBTASK_COLUMNS)
    date_range = pd.date_range(start, end, freq="D")

    # Count tasks added and completed per day (deduplicated by ID)
    added_per_day = []
    completed_per_day = []
    for d in date_range:
        day = d.normalize()
        # Count unique task IDs created on this day
        tasks_created = all_tasks[all_tasks["created_at"].dt.normalize() == day]
        task_additions = tasks_created["id"].nunique() if len(tasks_created) > 0 else 0

        # Count unique subtask IDs created on this day
        subtasks_created = all_subtasks[all_subtasks["created_at"].dt.normalize() == day]
        subtask_additions = subtasks_created["sub_id"].nunique() if len(subtasks_created) > 0 else 0

        added = task_additions + subtask_additions

        # Count unique task IDs completed on this day
        tasks_completed = all_tasks[
            all_tasks["done"]
            & all_tasks["completed_at"].notna()
            & (all_tasks["completed_at"].dt.normalize() == day)
        ]
        task_completions = tasks_completed["id"].nunique() if len(tasks_completed) > 0 else 0

        # Count unique subtask IDs completed on this day
        subtasks_completed = all_subtasks[
            all_subtasks["done"]
            & all_subtasks["completed_at"].notna()
            & (all_subtasks["completed_at"].dt.normalize() == day)
        ]
        subtask_completions = subtasks_completed["sub_id"].nunique() if len(subtasks_completed) > 0 else 0

        completed = task_completions + subtask_completions

        added_per_day.append(added)
        completed_per_day.append(completed)

    fig, ax = plt.subplots(figsize=(12, 4), dpi=150)
    fig.patch.set_facecolor(colors["bg"])
    ax.set_facecolor(colors["panel"])

    dates = date_range.to_pydatetime()
    dates_num = mdates.date2num(dates)

    # Smooth the data with spline interpolation (non-negative constraint)
    if len(dates) > 3:
        # Create high-resolution interpolation
        dates_smooth = np.linspace(dates_num[0], dates_num[-1], len(dates) * 10)

        spl_added = make_interp_spline(dates_num, added_per_day, k=min(3, len(dates)-1))
        added_smooth = np.maximum(0, spl_added(dates_smooth))

        spl_completed = make_interp_spline(dates_num, completed_per_day, k=min(3, len(dates)-1))
        completed_smooth = np.maximum(0, spl_completed(dates_smooth))

        dates_smooth_dt = mdates.num2date(dates_smooth)
    else:
        dates_smooth_dt = dates
        added_smooth = added_per_day
        completed_smooth = completed_per_day

    # Use fixed colors: grey for added, green for completed
    color_added = "#888888"
    color_completed = "#4CAF50"

    ax.fill_between(dates_smooth_dt, added_smooth, alpha=0.25, color=color_added, label="Added")
    ax.plot(dates_smooth_dt, added_smooth, color=color_added, linewidth=2.5)
    ax.fill_between(dates_smooth_dt, completed_smooth, alpha=0.25, color=color_completed, label="Completed")
    ax.plot(dates_smooth_dt, completed_smooth, color=color_completed, linewidth=2.5)

    ax.legend(fontsize=10, facecolor=colors["panel"], edgecolor="none",
              labelcolor=colors["text"])
    ax.tick_params(colors=colors["text"], labelsize=9)

    # Format x-axis based on time range
    if range_str in ["2months", "6months"]:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_minor_locator(mdates.WeekdayLocator())
    else:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d"))

    ax.set_xlabel("Date", color=colors["text"], fontsize=10)
    ax.set_ylabel("Tasks", color=colors["text"], fontsize=10)
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.grid(True, alpha=0.2, color=colors["grid_major"])

    for spine in ax.spines.values():
        spine.set_visible(False)

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=colors["bg"], bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@analytics_bp.route("/analytics/workout-history")
def workout_history():
    log_dir = current_app.config["LOG_DIR"]
    range_str = request.args.get("range", "2weeks")
    dark = request.cookies.get("darkMode", "true") == "true"
    colors = _get_theme_colors(dark)
    start, end = _parse_date_range(range_str)

    all_workouts = _load_all_logs(log_dir, "workouts", WORKOUT_COLUMNS)
    date_range = pd.date_range(start, end, freq="D")

    workout_colors = {
        "Home workout": "#ff6b9d",
        "Basketball": "#4ecdc4",
        "Gym workout": "#ffe66d",
    }

    # Deduplicate workouts first
    all_workouts_unique = all_workouts.drop_duplicates(subset=["workout_id"], keep="last")

    # Build data structure: for each day, list of (workout_type, calories) tuples
    daily_workouts = {}
    max_calories = 0

    for d in date_range:
        day = d.normalize()
        day_workouts = all_workouts_unique[all_workouts_unique["created_at"].dt.normalize() == day]
        workouts_list = []
        for _, row in day_workouts.iterrows():
            workout_type = row["workout_type"]
            calories = row["calories"] if pd.notna(row["calories"]) else 0
            workouts_list.append((workout_type, float(calories)))
            max_calories = max(max_calories, float(calories))
        daily_workouts[day] = workouts_list

    # Set y-max as the maximum calories across all workouts
    ymax = max(max_calories, 1)

    fig, ax = plt.subplots(figsize=(12, 4), dpi=150)
    fig.patch.set_facecolor(colors["bg"])
    ax.set_facecolor(colors["panel"])

    dates = date_range.to_pydatetime()

    # Plot bars: each workout gets a bar with its actual calorie height.
    for i, day in enumerate(date_range):
        day_normalized = day.normalize()
        workouts = daily_workouts.get(day_normalized, [])
        num_workouts = len(workouts)

        if num_workouts == 0:
            continue

        # Calculate bar width: divide the standard bar width by number of workouts
        base_width = 0.8
        bar_width = base_width / num_workouts

        # Position bars side by side, centered on the date
        for j, (workout_type, calories) in enumerate(workouts):
            # Offset from center: shift left by half total width, then position each bar
            offset = -base_width / 2 + bar_width / 2 + j * bar_width
            position = dates[i] + pd.Timedelta(days=offset)

            color = workout_colors.get(workout_type, "#cccccc")
            ax.bar(
                position,
                calories,
                width=bar_width,
                color=color,
                alpha=0.7,
                edgecolor="none",
            )

    # Create legend with workout types
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor=color, alpha=0.7, label=workout_type)
        for workout_type, color in workout_colors.items()
    ]
    ax.legend(handles=legend_elements, fontsize=10, facecolor=colors["panel"],
              edgecolor="none", labelcolor=colors["text"], loc="upper left")

    ax.tick_params(colors=colors["text"], labelsize=9)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d"))
    ax.set_xlabel("Date", color=colors["text"], fontsize=10)
    ax.set_ylabel("Calories (kcal)", color=colors["text"], fontsize=10)
    ax.set_ylim(0, ymax * 1.1)  # Add 10% padding above ymax
    ax.grid(True, alpha=0.2, color=colors["grid_major"], axis="y")

    for spine in ax.spines.values():
        spine.set_visible(False)

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=colors["bg"], bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return send_file(buf, mimetype="image/png")
