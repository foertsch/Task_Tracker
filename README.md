# Task Tracker

Task Tracker is a local-first productivity and fitness tracker built with Flask, Jinja templates, HTMX, and CSV-backed persistence. It covers personal task management, time-sensitive planning, workouts, lightweight analytics, and a few optional local integrations without requiring a database.

## Stack

- Backend: Python 3, Flask, pandas
- Frontend: Jinja templates, HTMX, SortableJS, a small shared `static/js/app.js`
- Charts: matplotlib + SciPy, served as PNG endpoints
- Storage: daily CSV snapshots
- Integrations:
  - Bring! API
  - macOS Calendar.app via AppleScript
  - macOS Notes export helper

## Main Features

### Tasks

- create, complete, delete, and reorder tasks grouped by annotation
- expand/collapse subtask panels
- auto-shortlist and manually shortlist actionable items
- dark mode with a persisted browser preference

### Time Sensitive Planning

- dedicated `Time Sensitive` annotation
- due date and optional due time
- recurrence options including daily, every two days, weekly, biweekly, and monthly
- calendar strip views
- auto-shortlisting for items due today or tomorrow

### Calendar Integration

- manual sync of `Time Sensitive` tasks to Calendar.app
- calendar picker with support for a dedicated `Task Tracker` calendar
- default event window of `9:00 AM` to `10:00 AM` for date-only tasks
- reminders at `30` and `5` minutes before
- completion renames linked events to `[Done] ...`
- deletion removes linked events

### Workouts

- home workout logging with per-set tracking
- basketball logging by duration
- gym pull-ups by reps/sets
- rowing by distance
- cumulative calorie chart over time

## Test Status

The automated core suite is green:

```bash
python3 -m pytest -q
```

## Project Layout

```text
Task_Tracker/
├── app.py
├── config.py
├── models/
├── routes/
├── services/
├── static/
├── templates/
├── scripts/
├── docs/
├── tests/
└── README.md
```

Key modules:

- app.py: Flask entry point
- models/tasks.py: task and subtask persistence / behavior
- models/workouts.py: workout persistence, calorie model, backfill helpers
- routes/tasks.py: task, shortlist, and calendar-related routes
- routes/workouts.py: workout routes and HTMX panel refreshes
- routes/analytics.py: chart endpoints
- services/calendar_service.py: macOS Calendar bridge
- docs/plans/: implementation plans and roadmap notes
- docs/summaries/: architecture and feature summaries
- scripts/maintenance/: one-off maintenance and recovery helpers

## Data Model

The app writes daily CSV snapshots for:

- tasks
- subtasks
- workouts
- workout sets

Notable task fields now include:

- `due_date`
- `due_time`
- `recurrence`
- `calendar_id`
- `calendar_name`
- `calendar_event_id`
- `calendar_sync_state`

Notable workout fields now include:

- `exercise`
- `repetitions`
- `set_count`
- `duration_minutes`
- `distance_km`
- `calories`

## Setup

### Requirements

- Python 3.9+
- `pip`
- optional: Playwright for browser smoke tests
- optional: Bring! credentials for shopping-list sync
- optional: macOS for Calendar sync, Notes export, and the app bundle

### Install dependencies

```bash
./setup.sh
```

Manual setup also works:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
```

For browser smoke-test support:

```bash
./setup.sh --dev
```

## Running the App

### Direct Python launch

```bash
./.venv/bin/python app.py
```

The app runs at `http://127.0.0.1:7463`.

### Windows launch

On Windows, use direct Python launch rather than the macOS app bundle or shell scripts.

In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

Then open:

```text
http://127.0.0.1:7463
```

This should cover the core app:

- tasks
- subtasks
- shortlist
- workouts
- analytics

These integrations remain macOS-specific:

- Calendar sync
- Notes export
- `Task Tracker.app`
- `scripts/startup.sh`

### Startup script

```bash
./scripts/startup.sh
```

### macOS app bundle

Open `Task Tracker.app`.

## Running Tests

Core suite:

```bash
python3 -m pytest -q
```

Optional browser smoke tests:

```bash
python3 -m pytest -q tests/test_ui_smoke.py
```

## Platform Support

### macOS

Best-supported platform. This includes the Calendar integration, Notes export helper, startup script, and app bundle.

### Windows

The core web app should run with direct Python launch, but macOS-specific integrations do not.

Expected to work or be close to working:

- core Flask app
- tasks, subtasks, shortlist, workouts, analytics
- Bring integration, assuming dependencies are installed

Not currently Windows-native:

- Calendar sync in calendar_service.py
- Notes export in scripts/maintenance/export_to_notes.py
- macOS app bundle in Task Tracker.app
- shell-first startup flow in startup.sh

In short:

- core app: mostly yes
- full feature set: no, not yet

### Linux

Similar to Windows: the core Flask app is the realistic target, while macOS-specific integrations are unavailable.

## Bring! Integration

Bring! sync is routed through bring_sync.py. To configure it:

```bash
python3 scripts/setup_bring.py
```

## Notes Export

The Notes export helper is separate from the main Flask app:

```bash
python3 scripts/maintenance/export_to_notes.py
```

This is macOS-specific.

## Development Notes

- The app is intended for local use and binds to `127.0.0.1`.
- CSV persistence is simple and transparent, but there is no concurrency protection.
- Historical workout calories can be recalculated with scripts/maintenance/recalculate_workout_calories.py.
- Workout architecture notes live in docs/summaries/WORKOUT_SUMMARY.md.
