# Task Tracker

Task Tracker is a personal productivity and fitness tracker built with Flask, Jinja templates, HTMX, and CSV-backed persistence. It manages tasks, subtasks, workouts, lightweight analytics, and a Bring! shopping-list sync flow without requiring a database.

## Current Stack

- Backend: Python 3, Flask, pandas
- Frontend: server-rendered Jinja templates, HTMX, SortableJS
- Charts: matplotlib + SciPy, served as PNG endpoints
- Storage: daily CSV files in `scripts/logs/`
- Integrations: Bring! API, macOS Notes export helper scripts

## Features

- Create, complete, delete, and reorder tasks grouped by annotation
- Add subtasks and expand/collapse subtask panels
- Shortlist non-shopping subtasks in the sidebar for quicker day-to-day focus
- Track workouts, including per-set completion for home workouts
- View task and workout history charts
- Toggle dark mode with a persisted browser preference
- Sync a Bring! shopping list from the app UI
- Auto-shutdown after 30 minutes of inactivity

## Project Layout

```text
Task_Tracker/
├── app.py
├── config.py
├── requirements.txt
├── models/
│   ├── csv_store.py
│   ├── tasks.py
│   └── workouts.py
├── routes/
│   ├── analytics.py
│   ├── bring.py
│   ├── tasks.py
│   └── workouts.py
├── templates/
│   ├── base.html
│   ├── index.html
│   └── partials/
├── static/
│   ├── css/styles.css
│   └── js/app.js
├── scripts/
│   ├── bring_sync.py
│   ├── export_to_notes.py
│   ├── setup_bring.py
│   ├── startup.sh
│   └── logs/
├── tests/
├── Task Tracker.app/
└── setup.sh
```

## Data Model

The app uses CSV files written per day in `scripts/logs/`.

### Tasks

`tasks_YYYY-MM-DD.csv`

- `id`
- `task`
- `annotation`
- `order`
- `done`
- `created_at`
- `completed_at`

### Subtasks

`subtasks_YYYY-MM-DD.csv`

- `sub_id`
- `parent_id`
- `title`
- `done`
- `shortlisted`
- `shortlist_added_at`
- `created_at`
- `completed_at`

### Workouts

`workouts_YYYY-MM-DD.csv`

- `workout_id`
- `workout_type`
- `notes`
- `exercise`
- `repetitions`
- `set_count`
- `duration_minutes`
- `calories`
- `done`
- `created_at`
- `completed_at`

### Workout Sets

`workout_sets_YYYY-MM-DD.csv`

- `set_id`
- `workout_id`
- `label`
- `done`
- `created_at`
- `completed_at`

## How It Works

1. A route creates a `TaskStore` or `WorkoutStore` using `LOG_DIR`.
2. The store loads the latest matching CSVs and normalizes them to the expected schema.
3. CRUD actions mutate pandas DataFrames and write the updated state to today's CSV files.
4. The route renders an HTML partial.
5. HTMX swaps the updated partial into the page.

This keeps the app simple and local-first, with no database or client-side state framework.

## Shortlist Behavior

- Only non-shopping subtasks can be shortlisted
- Shortlisted items appear in the sidebar under `Shortlisted`
- Each row shows the subtask title, parent task title, and a relative added label
- Completing an item from the shortlist updates the underlying subtask and removes it from the shortlist
- Removing an item from the shortlist does not delete the subtask
- Re-adding an item resets its shortlist timestamp

## Setup

### Requirements

- Python 3.9+
- `pip`
- Optional: macOS for the app bundle and Notes export
- Optional: Bring! credentials for shopping-list sync

### Install dependencies

```bash
./setup.sh
```

This creates and uses a repo-local `.venv`.

If you prefer the manual route:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
```

For optional browser smoke-test support:

```bash
./setup.sh --dev
```

## Running the App

### Option 1: direct Flask launch

```bash
./.venv/bin/python app.py
```

The app runs on `http://127.0.0.1:7463`.

### Option 2: startup script

```bash
./scripts/startup.sh
```

If required runtime packages are missing, the startup flow now attempts to install `requirements.txt` automatically before launching.

### Option 3: macOS app bundle

Open `Task Tracker.app`.

The app bundle also attempts to bootstrap missing runtime Python dependencies on first launch.

## Running Tests

```bash
python3 -m pytest -q
```

Optional browser smoke tests use Playwright and are installed by `./setup.sh --dev`.

CI runs both the regular test suite and the browser smoke tests on GitHub Actions.

## Bring! Integration

Bring! sync is routed through `scripts/bring_sync.py`. To configure it, use:

```bash
python3 scripts/setup_bring.py
```

Once configured, the app can:

- refresh the active list
- add local items
- push pending additions
- complete items
- remove items
- switch the active Bring! list

## Notes Export

The repository also includes a macOS Notes export helper:

```bash
python3 scripts/export_to_notes.py
```

This is separate from the main Flask UI and is intended for local macOS workflows.

## Development Notes

- `README.md` documents the current Flask app.
- `CLAUDE.md` contains a compact architecture summary for coding agents.
- The app binds to `127.0.0.1`, so it is intended for local use.
- CSV persistence is simple and transparent, but there is no concurrency protection.

## Verification

Current verification run:

- `python3 -m pytest -q` -> `77 passed`
