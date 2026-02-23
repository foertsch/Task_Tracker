# Task Tracker - Codebase Summary for Claude

## Overview
Personal productivity & fitness tracking application built with **Flask + HTMX** (Python) with CSV file-based storage. Migrated from R Shiny.

## Tech Stack
- **Backend:** Python Flask with Jinja2 templates
- **Frontend:** HTMX for interactivity, SortableJS for drag-and-drop
- **Charts:** matplotlib (served as PNG images)
- **External Integrations:** Python (Bring! API, macOS Notes)
- **Storage:** Daily CSV files (no database)
- **Deployment:** macOS app bundle + CLI scripts

## Directory Structure
```
Task_Tracker/
├── app.py                     # Flask app entry point + create_app()
├── config.py                  # LOG_DIR, SCRIPT_DIR, PORT settings
├── requirements.txt           # Python dependencies
├── models/
│   ├── csv_store.py           # Shared CSV load/save/normalize logic
│   ├── tasks.py               # TaskStore: task + subtask CRUD
│   └── workouts.py            # WorkoutStore: workout + set CRUD
├── routes/
│   ├── tasks.py               # Task endpoints (HTMX partials)
│   ├── workouts.py            # Workout endpoints
│   ├── analytics.py           # Chart image endpoints (matplotlib)
│   └── bring.py               # Bring! integration endpoints
├── templates/
│   ├── base.html              # Layout, HTMX/SortableJS includes
│   ├── index.html             # Main page
│   └── partials/              # HTMX partial templates
│       ├── task_sections.html # All task sections (undone, created, completed)
│       ├── task_columns.html  # Annotation-grouped task columns
│       ├── task_card.html     # Single task card
│       ├── task_list.html     # Simple task list
│       ├── subtask_panel.html # Subtask expansion panel
│       ├── workout_section.html
│       ├── workout_card.html
│       ├── workout_sets.html
│       └── bring_section.html
├── static/
│   ├── css/styles.css         # CSS with custom properties for dark/light mode
│   └── js/app.js              # SortableJS init, dark mode, inactivity timer
├── scripts/
│   ├── bring_sync.py          # Bring! shopping list API client
│   ├── setup_bring.py         # Bring! credential setup
│   ├── export_to_notes.py     # macOS Notes export
│   ├── startup.sh             # Launch script
│   └── logs/                  # Daily CSV data (symlink to iCloud)
├── tests/
│   ├── test_models.py         # Unit tests (43 tests)
│   ├── test_routes.py         # Route integration tests (21 tests)
│   └── conftest.py            # Fixtures
├── .github/workflows/test.yml # GitHub Actions CI
├── Task Tracker.app/          # macOS app bundle
└── setup.sh                   # One-click setup
```

## Data Models (CSV Schemas)

**tasks_YYYY-MM-DD.csv:**
- `id`, `task`, `annotation`, `done`, `created_at`, `completed_at`, `order`
- Annotations: Personal, Work, Official, Misc, Shopping list

**subtasks_YYYY-MM-DD.csv:**
- `sub_id`, `parent_id`, `title`, `done`, `created_at`, `completed_at`

**workouts_YYYY-MM-DD.csv:**
- `workout_id`, `workout_type`, `notes`, `exercise`, `repetitions`, `set_count`, `duration_minutes`, `calories`, `done`, `created_at`, `completed_at`

**workout_sets_YYYY-MM-DD.csv:**
- `set_id`, `workout_id`, `label`, `done`, `created_at`, `completed_at`

## Architecture

### HTMX Pattern
Server returns HTML partials that HTMX swaps into the DOM. No client-side framework.
```html
<button hx-post="/tasks/1/toggle" hx-target="#task-sections" hx-swap="innerHTML">Toggle</button>
```

### Data Flow
1. Route handler creates a `TaskStore`/`WorkoutStore` with the log directory
2. Store lazily loads today's CSV (or most recent) on first access
3. CRUD operations mutate the in-memory DataFrame and call `save()` to write CSV
4. Route renders Jinja2 partial template with the updated data
5. HTMX swaps the partial into the page

### State Management
- **Task/workout data:** CSV files (read on each request, no in-memory caching between requests)
- **UI state** (expanded tasks, dark mode): Browser cookies + localStorage
- **Bring! state:** Flask session (server-side)

## Startup Flow
1. `startup.sh` or `Task Tracker.app` finds python3
2. Kills any existing process on port 7463
3. Runs: `python3 app.py`
4. Opens browser at `http://127.0.0.1:7463`
5. Auto-shuts down after 30 min of inactivity (JS timer → POST /shutdown)

## Running Tests
```bash
pytest tests/ -v
```
