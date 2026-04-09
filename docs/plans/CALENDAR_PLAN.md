# Plan: Time Sensitive Tasks + Calendar View

## Context

The Task Tracker app currently has no scheduling, due dates, or calendar functionality. Tasks only track creation/completion timestamps. The user wants a dedicated **"Time Sensitive"** annotation category with due dates, recurrence, a compact week calendar view, and auto-shortlisting for tasks due soon. Additionally, the UI wastes horizontal space due to centering — this needs fixing.

## Design Decisions

- **Separate category, not cross-cutting:** Time Sensitive is a new annotation. Calendar fields (due date, recurrence) only apply to this category. Existing categories remain untouched.
- **Time Sensitive tasks excluded from regular columns:** They get their own calendar section in the main panel, above the existing annotation columns.
- **Auto-shortlist:** Subtasks of Time Sensitive tasks due today or tomorrow are automatically shortlisted. Runs once per request during lazy data load.
- **Recurring tasks:** On completion, a new task is spawned with the next due date. No external scheduler needed.

---

## Implementation Steps

### Step 1: Schema Changes
**File:** `models/csv_store.py`
- Add `due_date` (string, `"YYYY-MM-DD"` or `""`) and `recurrence` (string, `"none"/"daily"/"weekly"/"monthly"`) to `TASK_COLUMNS`
- Bump `SCHEMA_VERSIONS["tasks"]` from 1 → 2
- In `normalize()`, default empty `recurrence` values to `"none"`
- Backward compatible: existing CSVs auto-gain new columns with empty defaults on load

### Step 2: Model Layer — Core Logic
**File:** `models/tasks.py`
- Add constant `TIME_SENSITIVE = "Time Sensitive"`
- Modify `add_task()` signature: accept optional `due_date=""` and `recurrence="none"` params, include in new row
- Modify `get_undone()`: exclude Time Sensitive tasks from regular column display
- Add `get_time_sensitive_undone()`: returns undone Time Sensitive tasks sorted by `due_date`
- Add `get_tasks_for_date(target_date)`: returns Time Sensitive tasks due on a specific date
- Add `get_calendar_data(num_days=7)`: returns list of day dicts with date info + task counts for the calendar strip
- Add `auto_shortlist_due_tasks()`: for undone Time Sensitive tasks due today/tomorrow, auto-shortlist their undone subtasks. Guarded to run once per store instance.
- Wire `auto_shortlist_due_tasks()` into the `tasks` property getter (after `_assign_order_if_missing()`)
- Modify `toggle_task()`: when completing a Time Sensitive recurring task, spawn next occurrence with calculated next due date
- Add `_next_due_date(current_due, recurrence)`: pure date math (daily=+1d, weekly=+7d, monthly=+1mo). No new dependencies.

### Step 3: Route Changes
**File:** `routes/tasks.py`
- Modify `add_task()` route: read `due_date` and `recurrence` from form, pass to `store.add_task()`
- Add `GET /calendar/section` endpoint: renders calendar strip partial with `num_days` (default 7) and optional `date` filter param
- Modify `_render_task_ui()` / `_render_sections()`: include calendar section as OOB swap when Time Sensitive tasks are affected
- Add helper to build task dicts with `due_date_label` (e.g. "Today", "Tomorrow", "Mar 25") and `is_overdue` flag for template use

### Step 4: Templates

**New file:** `templates/partials/calendar_section.html`
- Calendar strip: horizontal row of day cells (weekday abbreviation + date number + task count badge)
- Expand/collapse button: toggles between 7 days and 28 days via HTMX GET
- Day click: filters displayed tasks to that date (or shows all if clicked again)
- Below the strip: list of Time Sensitive task cards (filtered or all), reusing `task_card.html`
- Wrapped in a `.well` container consistent with existing UI

**Modify:** `templates/partials/task_sections.html`
- Add `<div id="calendar-section">` at the top, loaded via `hx-get="/calendar/section" hx-trigger="load"`

**Modify:** `templates/index.html`
- Add "Time Sensitive" button to annotation button group
- Add conditional date picker + recurrence dropdown (hidden by default, shown when Time Sensitive selected)
- Update `selectAnnotation()` JS to toggle visibility of time-sensitive fields
- Update `resetAnnotationSelection()` to hide fields and clear values

**Modify:** `templates/partials/task_card.html`
- Add due-date badge (e.g. "Due Tomorrow", "Overdue") when task has a due_date
- Add recurrence icon/label when task is recurring

### Step 5: CSS
**File:** `static/css/styles.css`

**Layout fix:**
- Remove `max-width: 1400px` and `margin: 0 auto` from `.app-layout`
- Reduce `body` padding from `20px` to `12px`

**New styles:**
- `--ann-time-sensitive` color for both light (`#fce4ec` — soft pink) and dark (`#5a1f2e` — dark rose) themes
- `.calendar-strip`: horizontal flex, `gap: 4px`, `overflow-x: auto`
- `.calendar-day`: flex column, `min-width: 48px`, rounded, hover + today + selected states
- `.calendar-badge`: small red circle with task count
- `.due-date-badge`: inline label, with `.overdue` variant in red
- `#time-sensitive-fields`: form fields for date/recurrence, hidden by default

### Step 6: JS Updates
**File:** `templates/index.html` (inline script)
- `selectAnnotation()`: add toggle for `#time-sensitive-fields` visibility based on annotation value
- `resetAnnotationSelection()`: hide `#time-sensitive-fields`, clear date input, reset recurrence to "none"

### Step 7: Tests
**File:** `tests/test_models.py` — new `TestTimeSensitive` class:
- `test_add_time_sensitive_task` — due_date and recurrence stored correctly
- `test_get_undone_excludes_time_sensitive` — regular view doesn't show TS tasks
- `test_get_time_sensitive_undone` — returns only TS undone tasks
- `test_get_calendar_data` — correct date range and task counts
- `test_auto_shortlist_due_today` — subtasks auto-shortlisted
- `test_auto_shortlist_due_tomorrow` — subtasks auto-shortlisted
- `test_auto_shortlist_skips_future` — no shortlist for tasks due in 3+ days
- `test_auto_shortlist_idempotent` — already-shortlisted subtasks unchanged
- `test_spawn_recurring_daily/weekly/monthly` — next task created with correct due date
- `test_no_spawn_when_recurrence_none` — non-recurring tasks don't spawn
- `test_toggle_back_no_spawn` — un-completing doesn't create duplicates

**File:** `tests/test_routes.py` — new `TestTimeSensitiveRoutes` class:
- `test_add_time_sensitive_task` — POST with due_date/recurrence
- `test_calendar_section_loads` — GET `/calendar/section` returns 200
- `test_calendar_section_expanded` — GET with `days=28`
- `test_time_sensitive_not_in_regular_sections` — TS tasks absent from annotation columns

---

## Files Modified (summary)
| File | Change |
|------|--------|
| `models/csv_store.py` | Schema: add due_date, recurrence columns |
| `models/tasks.py` | Core logic: calendar queries, auto-shortlist, recurring spawn |
| `routes/tasks.py` | Routes: form handling, calendar endpoint, OOB refresh |
| `templates/index.html` | UI: annotation button, date/recurrence fields, JS |
| `templates/partials/calendar_section.html` | **New:** calendar strip + TS task list |
| `templates/partials/task_sections.html` | Include calendar section at top |
| `templates/partials/task_card.html` | Due-date badge on cards |
| `static/css/styles.css` | Layout fix + calendar + TS color |
| `tests/test_models.py` | ~11 new unit tests |
| `tests/test_routes.py` | ~4 new integration tests |

## Verification
1. `pytest tests/ -v` — all existing + new tests pass
2. Manual: start app, create Time Sensitive task with due date → appears in calendar strip
3. Manual: verify existing Personal/Work/Official tasks unaffected
4. Manual: create TS task due tomorrow with subtasks → subtasks appear in shortlist
5. Manual: complete recurring TS task → new task spawned with next due date
6. Manual: verify layout is flush-left with no wasted horizontal space
