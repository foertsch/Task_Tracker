"""Integration tests for Flask routes."""

from __future__ import annotations

from datetime import date, timedelta
import os
import tempfile
from types import SimpleNamespace

import pytest

from app import create_app
from routes import bring as bring_routes
from routes import tasks as task_routes


@pytest.fixture
def app():
    """Create a Flask app with a temporary log directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        os.environ["FLASK_SECRET_KEY"] = "test-secret"
        application = create_app()
        application.config["LOG_DIR"] = tmpdir
        application.config["TESTING"] = True
        yield application


@pytest.fixture
def client(app):
    return app.test_client()


# ── Page loading ─────────────────────────────────


class TestPageLoading:
    def test_index(self, client):
        r = client.get("/")
        assert r.status_code == 200
        assert b"Task Tracker" in r.data
        assert b"Time Sensitive" in r.data
        assert b"due_date" in r.data
        assert b"due_time" in r.data
        assert r.data.index(b'id="shortlist-section"') < r.data.index(b"<h3>Add Task</h3>")
        assert b"describe the project" in r.data
        assert b"Data storage" in r.data
        assert b"Backup storage" in r.data

    def test_index_task_chart_uses_cache_busted_urls_for_thumbnail_and_hover(self, client):
        r = client.get("/")

        assert r.status_code == 200
        assert r.data.count(b"/analytics/task-history?range=2weeks&t=") >= 2

    def test_task_sections(self, client):
        r = client.get("/tasks/sections")
        assert r.status_code == 200
        assert b"Tasks Created Today" not in r.data
        assert b"Tasks Completed Today" not in r.data

    def test_workout_section(self, client):
        r = client.get("/workouts/section")
        assert r.status_code == 200

    def test_bring_section(self, client):
        r = client.get("/bring/section")
        assert r.status_code == 200

    def test_task_stats(self, client):
        r = client.get("/tasks/stats")
        assert r.status_code == 200
        assert b"Added today" in r.data


# ── Task CRUD ────────────────────────────────────


class TestTaskRoutes:
    def test_add_task(self, client):
        r = client.post("/tasks", data={"task": "Test task", "annotation": "Personal"})
        assert r.status_code == 200
        assert b"Test task" in r.data

    def test_add_empty_task(self, client):
        r = client.post("/tasks", data={"task": "", "annotation": "Personal"})
        assert r.status_code == 200
        # Should not crash, just no task added

    def test_toggle_task(self, client):
        # Add a task first
        client.post("/tasks", data={"task": "Toggle me", "annotation": "Work"})
        # Toggle it (id=1)
        r = client.post("/tasks/1/toggle")
        assert r.status_code == 200

    def test_delete_task(self, client):
        client.post("/tasks", data={"task": "Archive me", "annotation": "Misc"})
        r = client.delete("/tasks/1")
        assert r.status_code == 200
        assert b"Archive me" not in r.data

    def test_delete_archives_not_destroys(self, client, app):
        client.post("/tasks", data={"task": "Archive me", "annotation": "Personal"})
        client.delete("/tasks/1")
        with app.app_context():
            store = task_routes._get_store()
            assert len(store.tasks) == 1
            assert bool(store.tasks.at[0, "archived"]) is True

    def test_task_card_shows_subtask_progress_bar(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Sub A"})
        client.post("/tasks/1/subtasks", data={"title": "Sub B"})
        client.post("/subtasks/1/toggle")

        r = client.get("/tasks/sections")
        assert r.status_code == 200
        assert b"subtask-progress" in r.data
        assert b"1/2" in r.data

    def test_reorder_tasks(self, client):
        client.post("/tasks", data={"task": "A", "annotation": "Personal"})
        client.post("/tasks", data={"task": "B", "annotation": "Personal"})
        r = client.post("/tasks/reorder", json={"annotation": "Personal", "ids": [2, 1]})
        assert r.status_code == 204

    def test_add_time_sensitive_task(self, client):
        due_today = date.today().isoformat()
        r = client.post(
            "/tasks",
            data={
                "task": "Renew license",
                "annotation": "Time Sensitive",
                "due_date": due_today,
                "due_time": "09:30",
                "recurrence": "weekly",
            },
        )
        assert r.status_code == 200
        assert b"Renew license" in r.data
        assert b"Time Sensitive" in r.data
        assert b"Due Today" in r.data
        assert b"9:30" in r.data
        assert b"Weekly" in r.data

    def test_calendar_section_loads(self, client):
        client.post(
            "/tasks",
            data={
                "task": "Prepare taxes",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "recurrence": "none",
            },
        )

        r = client.get("/calendar/section")

        assert r.status_code == 200
        assert b"Time Sensitive" in r.data
        assert b"Prepare taxes" in r.data

    def test_calendar_section_expanded(self, client):
        r = client.get("/calendar/section?days=28")

        assert r.status_code == 200
        assert b"Show 7 Days" in r.data
        assert b"calendar-strip compact" in r.data
        assert b"palette-chip" not in r.data

    def test_time_sensitive_not_in_regular_sections(self, client):
        client.post("/tasks", data={"task": "Desk task", "annotation": "Personal"})
        client.post(
            "/tasks",
            data={
                "task": "Doctor appointment",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "recurrence": "none",
            },
        )

        r = client.get("/tasks/sections")

        assert r.status_code == 200
        assert b"Desk task" in r.data
        assert r.data.count(b"Doctor appointment") == 1

    def test_task_sections_render_undone_before_time_sensitive(self, client):
        client.post("/tasks", data={"task": "Desk task", "annotation": "Personal"})
        client.post(
            "/tasks",
            data={
                "task": "Doctor appointment",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "recurrence": "none",
            },
        )

        r = client.get("/tasks/sections")

        assert r.status_code == 200
        assert r.data.index(b"Current Undone Tasks") < r.data.index(b"Time Sensitive")

    def test_calendar_section_uses_full_width_layout_for_seven_days(self, client):
        r = client.get("/calendar/section?days=7")

        assert r.status_code == 200
        assert b"calendar-strip full-width" in r.data

    def test_calendar_section_projects_daily_recurring_task_into_future_dates(self, client):
        client.post(
            "/tasks",
            data={
                "task": "Daily check-in",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "recurrence": "daily",
            },
        )

        target = (date.today()).toordinal() + 3
        target_date = date.fromordinal(target).isoformat()
        r = client.get(f"/calendar/section?days=7&date={target_date}")

        assert r.status_code == 200
        assert b"Daily check-in" in r.data

    def test_add_time_sensitive_task_supports_new_recurrence_options(self, client):
        r = client.post(
            "/tasks",
            data={
                "task": "Alternate-day habit",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "recurrence": "every_two_days",
            },
        )

        assert r.status_code == 200
        assert b"Every 2 Days" in r.data

    def test_calendar_sync_form_loads_available_calendars(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        class StubCalendarService:
            def get_calendar_choices(self):
                return [
                    SimpleNamespace(identifier="Task Tracker", name="Task Tracker"),
                    SimpleNamespace(identifier="Work", name="Work"),
                ]

        monkeypatch.setattr(task_routes, "_get_calendar_service", lambda: StubCalendarService())

        r = client.get("/tasks/1/calendar-sync?card_id=task-card-calendar-1")

        assert r.status_code == 200
        assert b"Task Tracker" in r.data
        assert b"Work" in r.data
        assert b'name="calendar_name"' in r.data

    def test_calendar_sync_form_uses_preferred_calendar_cookie(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        class StubCalendarService:
            def get_calendar_choices(self):
                return [
                    SimpleNamespace(identifier="Task Tracker", name="Task Tracker"),
                    SimpleNamespace(identifier="Work", name="Work"),
                ]

        monkeypatch.setattr(task_routes, "_get_calendar_service", lambda: StubCalendarService())
        client.set_cookie("preferred_calendar_name", "Work")

        r = client.get("/tasks/1/calendar-sync?card_id=task-card-calendar-1")

        assert r.status_code == 200
        assert b'<option value="Work" selected>' in r.data

    def test_schedule_edit_form_loads_for_time_sensitive_task(self, client):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": "2026-03-24",
                "due_time": "09:00",
            },
        )

        r = client.get("/tasks/1/schedule-edit?card_id=task-card-calendar-1")

        assert r.status_code == 200
        assert b'name="due_date"' in r.data
        assert b'value="2026-03-24"' in r.data
        assert b'name="due_time"' in r.data
        assert b'value="09:00"' in r.data

    def test_calendar_sync_updates_task_card(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        def run_inline(log_dir, task_id, calendar_name):
            assert calendar_name == "Task Tracker"
            store = task_routes.TaskStore(log_dir)
            store.update_calendar_sync(
                task_id,
                calendar_id="Task Tracker",
                calendar_name="Task Tracker",
                calendar_event_id="event-123",
                calendar_sync_state="synced",
                calendar_last_error="",
            )

        monkeypatch.setattr(task_routes, "_start_calendar_sync_job", run_inline)

        r = client.post(
            "/tasks/1/calendar-sync",
            data={"calendar_name": "Task Tracker", "card_id": "task-card-calendar-1"},
        )
        status = client.get("/tasks/1/calendar-sync/status?card_id=task-card-calendar-1")

        assert r.status_code == 200
        assert b"Syncing to Calendar in the background..." in r.data
        assert status.status_code == 200
        assert b"Calendar: Task Tracker" in status.data

    def test_calendar_sync_error_renders_on_task_card(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        def run_inline(log_dir, task_id, calendar_name):
            store = task_routes.TaskStore(log_dir)
            store.mark_calendar_sync_error(task_id, "Calendar permission denied")

        monkeypatch.setattr(task_routes, "_start_calendar_sync_job", run_inline)

        r = client.post(
            "/tasks/1/calendar-sync",
            data={"calendar_name": "Task Tracker", "card_id": "task-card-calendar-1"},
        )
        status = client.get("/tasks/1/calendar-sync/status?card_id=task-card-calendar-1")

        assert r.status_code == 200
        assert b"Syncing to Calendar in the background..." in r.data
        assert status.status_code == 200
        assert b"Calendar sync failed: Calendar permission denied" in status.data

    def test_calendar_sync_returns_immediate_syncing_state(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        started = []

        def do_nothing(log_dir, task_id, calendar_name):
            started.append((log_dir, task_id, calendar_name))

        monkeypatch.setattr(task_routes, "_start_calendar_sync_job", do_nothing)

        r = client.post(
            "/tasks/1/calendar-sync",
            data={"calendar_name": "Task Tracker", "card_id": "task-card-calendar-1"},
        )

        assert r.status_code == 200
        assert b"Syncing to Calendar in the background..." in r.data
        assert started and started[0][1:] == (1, "Task Tracker")
        cookie_values = [value for key, value in r.headers if key.lower() == "set-cookie"]
        assert any("preferred_calendar_name=" in value and "Task" in value and "Tracker" in value for value in cookie_values)

    def test_calendar_sync_status_returns_204_while_syncing(self, client):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        app = client.application
        with app.app_context():
            store = task_routes._get_store()
            store.update_calendar_sync(
                1,
                calendar_id="",
                calendar_name="Task Tracker",
                calendar_event_id="",
                calendar_sync_state="syncing",
                calendar_last_error="",
            )

        r = client.get("/tasks/1/calendar-sync/status?card_id=task-card-calendar-1")

        assert r.status_code == 204

    def test_updating_synced_schedule_updates_calendar_event(self, client, monkeypatch):
        future = (date.today() + timedelta(days=5)).isoformat()
        new_due = (date.today() + timedelta(days=6)).isoformat()
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": future,
                "due_time": "09:00",
            },
        )

        app = client.application
        with app.app_context():
            store = task_routes._get_store()
            store.update_calendar_sync(
                1,
                calendar_id="Task Tracker",
                calendar_name="Task Tracker",
                calendar_event_id="event-123",
                calendar_sync_state="synced",
                calendar_last_error="",
            )

        updated = []

        class StubCalendarService:
            @staticmethod
            def _event_window_for_task(task):
                return ("start", "end")

            def update_event_schedule(self, calendar_name, event_id, title, start_at, end_at):
                updated.append((calendar_name, event_id, title, start_at, end_at))

        monkeypatch.setattr(task_routes, "_get_calendar_service", lambda: StubCalendarService())

        r = client.post(
            "/tasks/1/schedule",
            data={
                "due_date": new_due,
                "due_time": "14:30",
                "card_id": "task-card-calendar-1",
            },
        )

        assert r.status_code == 200
        assert ("Task Tracker", "event-123", "Prepare slides", "start", "end") in updated
        assert b"14:30" in r.data

    def test_updating_unsynced_schedule_updates_task_only(self, client):
        future = (date.today() + timedelta(days=5)).isoformat()
        new_due = (date.today() + timedelta(days=7)).isoformat()
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": future,
                "due_time": "09:00",
            },
        )

        r = client.post(
            "/tasks/1/schedule",
            data={
                "due_date": new_due,
                "due_time": "",
                "card_id": "task-card-calendar-1",
            },
        )

        assert r.status_code == 200
        assert b"9:00" not in r.data

    def test_toggle_synced_task_renames_calendar_event(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        app = client.application
        with app.app_context():
            store = task_routes._get_store()
            store.update_calendar_sync(
                1,
                calendar_id="Task Tracker",
                calendar_name="Task Tracker",
                calendar_event_id="event-123",
                calendar_sync_state="synced",
                calendar_last_error="",
            )

        events = []

        class StubCalendarService:
            def rename_event_done(self, calendar_name, event_id, title):
                events.append(("done", calendar_name, event_id, title))

            def restore_event_title(self, calendar_name, event_id, title):
                events.append(("restore", calendar_name, event_id, title))

        monkeypatch.setattr(task_routes, "_get_calendar_service", lambda: StubCalendarService())

        r1 = client.post("/tasks/1/toggle")
        r2 = client.post("/tasks/1/toggle")

        assert r1.status_code == 200
        assert r2.status_code == 200
        assert ("done", "Task Tracker", "event-123", "Prepare slides") in events
        assert ("restore", "Task Tracker", "event-123", "Prepare slides") in events

    def test_toggle_recurring_synced_task_spawns_unsynced_follow_up_instance(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Weekly review",
                "annotation": "Time Sensitive",
                "due_date": "2026-03-24",
                "due_time": "09:00",
                "recurrence": "weekly",
            },
        )

        app = client.application
        with app.app_context():
            store = task_routes._get_store()
            store.update_calendar_sync(
                1,
                calendar_id="Task Tracker",
                calendar_name="Task Tracker",
                calendar_event_id="event-123",
                calendar_sync_state="synced",
                calendar_last_error="",
            )

        class StubCalendarService:
            def rename_event_done(self, calendar_name, event_id, title):
                return None

        monkeypatch.setattr(task_routes, "_get_calendar_service", lambda: StubCalendarService())

        r = client.post("/tasks/1/toggle")

        assert r.status_code == 200
        with app.app_context():
            store = task_routes._get_store()
            next_task = store.tasks[store.tasks["done"] == False].iloc[0]
        assert next_task["task"] == "Weekly review"
        assert next_task["due_date"] == "2026-03-31"
        assert next_task["calendar_name"] == "Task Tracker"
        assert next_task["calendar_event_id"] == ""
        assert next_task["calendar_sync_state"] == "none"

    def test_delete_synced_task_removes_calendar_event(self, client, monkeypatch):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
            },
        )

        app = client.application
        with app.app_context():
            store = task_routes._get_store()
            store.update_calendar_sync(
                1,
                calendar_id="Task Tracker",
                calendar_name="Task Tracker",
                calendar_event_id="event-123",
                calendar_sync_state="synced",
                calendar_last_error="",
            )

        deleted = []

        monkeypatch.setattr(
            task_routes,
            "_start_calendar_delete_job",
            lambda log_dir, calendar_name, event_id: deleted.append((log_dir, calendar_name, event_id)),
        )

        r = client.delete("/tasks/1")

        assert r.status_code == 200
        assert deleted and deleted[0][1:] == ("Task Tracker", "event-123")
        assert b"Prepare slides" not in r.data


# ── Subtask routes ───────────────────────────────


class TestSubtaskRoutes:
    def test_add_subtask(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        r = client.post("/tasks/1/subtasks", data={"title": "Child task"})
        assert r.status_code == 200

    def test_toggle_subtask(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Toggle me"})
        r = client.post("/subtasks/1/toggle")
        assert r.status_code == 200

    def test_delete_subtask(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Delete me"})
        r = client.delete("/subtasks/1")
        assert r.status_code == 200

    def test_expand_subtasks(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Sub"})
        r = client.get("/tasks/1/subtasks?expanded=true")
        assert r.status_code == 200
        assert b"Sub" in r.data

    def test_shortlist_section_loads(self, client):
        r = client.get("/shortlist/section")
        assert r.status_code == 200
        assert b"Shortlisted" in r.data

    def test_shortlist_section_auto_includes_due_soon_time_sensitive_tasks(self, client):
        client.post(
            "/tasks",
            data={
                "task": "Prepare slides",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "recurrence": "none",
            },
        )
        r = client.get("/shortlist/section")
        assert r.status_code == 200
        assert b"Prepare slides" in r.data
        assert b"Today" in r.data

    def test_shortlist_section_shows_due_time_for_timed_time_sensitive_tasks(self, client):
        client.post(
            "/tasks",
            data={
                "task": "Morning check-in",
                "annotation": "Time Sensitive",
                "due_date": date.today().isoformat(),
                "due_time": "09:00",
                "recurrence": "none",
            },
        )

        r = client.get("/shortlist/section")

        assert r.status_code == 200
        assert b"Morning check-in" in r.data
        assert b"Today @ 9:00" in r.data

    def test_shortlist_subtask_updates_sidebar(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Important subtask"})
        r = client.post("/subtasks/1/shortlist")
        assert r.status_code == 200
        assert b"Important subtask" in r.data
        assert b"Parent" in r.data
        assert b"Added today" in r.data

    def test_remove_subtask_from_shortlist_does_not_delete_it(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Important subtask"})
        client.post("/subtasks/1/shortlist")
        r = client.delete("/subtasks/1/shortlist")
        assert r.status_code == 200
        assert b"Nothing is on the to-do shortlist. Good job!" in r.data

        expanded = client.get("/tasks/1/subtasks?expanded=true")
        assert b"Important subtask" in expanded.data

    def test_toggle_shortlisted_subtask_completes_and_hides_from_shortlist(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Important subtask"})
        client.post("/subtasks/1/shortlist")
        r = client.post("/subtasks/1/toggle")
        assert r.status_code == 200
        assert b"Nothing is on the to-do shortlist. Good job!" in r.data

    def test_shopping_subtask_cannot_be_shortlisted(self, client):
        client.post("/tasks", data={"task": "Groceries", "annotation": "Shopping list"})
        client.post("/tasks/1/subtasks", data={"title": "Milk"})
        r = client.post("/subtasks/1/shortlist")
        assert r.status_code == 200
        assert b"Nothing is on the to-do shortlist. Good job!" in r.data


# ── Workout routes ───────────────────────────────


class TestWorkoutRoutes:
    def test_add_home_workout(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Home workout",
            "exercise": "Pushups",
            "reps": "10",
            "set_count": "3",
            "notes": "",
        })
        assert r.status_code == 200
        assert b"Pushups" in r.data
        assert b"Today's Workouts" in r.data
        assert b"/analytics/workout-history?range=2weeks&t=" in r.data
        assert b'id="workout-form-panel"' in r.data

    def test_add_basketball(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "30",
            "notes": "pickup game",
        })
        assert r.status_code == 200
        assert b"Basketball" in r.data
        assert b"30 min" in r.data

    def test_add_gym_pull_ups(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Gym workout",
            "exercise": "Pull ups",
            "reps": "8",
            "set_count": "3",
            "notes": "strict form",
        })

        assert r.status_code == 200
        assert b"Gym workout" in r.data
        assert b"Pull ups" in r.data
        assert b"8 reps" in r.data

    def test_add_gym_rowing(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Gym workout",
            "exercise": "Rowing",
            "distance_km": "2.5",
            "notes": "steady effort",
        })

        assert r.status_code == 200
        assert b"Gym workout" in r.data
        assert b"Rowing" in r.data
        assert b"2.5 km" in r.data

    def test_add_workout_success_keeps_form_panel_as_main_fragment(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Home workout",
            "exercise": "Pushups",
            "reps": "12",
            "set_count": "4",
            "notes": "",
        })

        assert r.status_code == 200
        assert b'id="workout-form-panel"' in r.data
        assert b'id="workout-lists-panel" hx-swap-oob="outerHTML"' in r.data
        assert b'id="workout-chart-panel" hx-swap-oob="outerHTML"' in r.data

    def test_add_workout_validation_error_stays_local_to_form_panel(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "",
            "notes": "pickup game",
        })

        assert r.status_code == 200
        assert b"Duration is required." in r.data
        assert b'id="workout-form-panel"' in r.data
        assert b"id=\"workout-lists-panel\"" not in r.data

    def test_add_gym_rowing_validation_error_stays_local_to_form_panel(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Gym workout",
            "exercise": "Rowing",
            "distance_km": "",
        })

        assert r.status_code == 200
        assert b"Distance rowed is required." in r.data
        assert b'id="workout-form-panel"' in r.data
        assert b"id=\"workout-lists-panel\"" not in r.data

    def test_toggle_workout(self, client):
        client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "30",
        })
        r = client.post("/workouts/1/toggle")
        assert r.status_code == 200
        assert b"No workouts today yet" in r.data
        assert b"Completed Workouts" in r.data
        assert b"Basketball" in r.data

    def test_delete_workout(self, client):
        client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "30",
        })
        r = client.delete("/workouts/1")
        assert r.status_code == 200
        assert b"No workouts today yet" in r.data

    def test_toggle_last_home_workout_set_moves_workout_to_completed(self, client):
        client.post("/workouts", data={
            "workout_type": "Home workout",
            "exercise": "Pushups",
            "reps": "10",
            "set_count": "1",
        })

        r = client.post("/workout-sets/1/toggle")

        assert r.status_code == 200
        assert b"No workouts today yet" in r.data
        assert b"Completed Workouts" in r.data
        assert b"Pushups" in r.data

    def test_workout_section_chart_src_changes_after_add(self, client):
        before = client.get("/workouts/section")
        client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "30",
        })
        after = client.get("/workouts/section")

        assert before.status_code == 200
        assert after.status_code == 200
        assert b"/analytics/workout-history?range=2weeks&t=" in before.data
        assert b"/analytics/workout-history?range=2weeks&t=" in after.data
        assert before.data != after.data


# ── Bring routes ────────────────────────────────


class TestBringRoutes:
    def test_refresh_bring_section_uses_mocked_sync(self, client, monkeypatch):
        calls = []

        def fake_run_bring_sync(action, items_file=None, extra_args=None):
            calls.append((action, items_file, extra_args))
            if action == "pull":
                return {
                    "items": [{"name": "Milk", "spec": "", "status": "to_buy"}],
                    "completed": [{"name": "Bread", "spec": "", "status": "completed"}],
                    "list_name": "Groceries",
                    "list_uuid": "list-123",
                }
            if action == "lists":
                return {"lists": [{"uuid": "list-123", "name": "Groceries"}]}
            raise AssertionError(f"Unexpected action: {action}")

        monkeypatch.setattr(bring_routes, "_run_bring_sync", fake_run_bring_sync)

        response = client.post("/bring/refresh")

        assert response.status_code == 200
        assert b"Milk" in response.data
        assert b"Bread" in response.data
        assert calls == [("pull", None, None), ("lists", None, None)]

    def test_add_and_push_bring_items_stays_in_test_session_only(self, client, monkeypatch, tmp_path):
        pushed = []

        def fake_run_bring_sync(action, items_file=None, extra_args=None):
            if action == "push":
                with open(items_file, "r", encoding="utf-8") as handle:
                    pushed.extend([line.strip() for line in handle if line.strip()])
                return {"success": True, "count": len(pushed)}
            raise AssertionError(f"Unexpected action: {action}")

        monkeypatch.setattr(bring_routes, "_run_bring_sync", fake_run_bring_sync)
        monkeypatch.setattr(bring_routes, "SCRIPT_DIR", str(tmp_path))

        add_response = client.post("/bring/add", data={"item": "Test item"})
        assert add_response.status_code == 200
        assert b"Test item" in add_response.data
        assert b"pending push" in add_response.data

        push_response = client.post("/bring/push")
        assert push_response.status_code == 200
        assert pushed == ["Test item"]
        assert b"Pushed 1 items" in push_response.data

        with client.session_transaction() as session:
            state = session["bring_state"]

        assert state["local_additions"] == []
        assert pushed == ["Test item"]

    def test_set_bring_list_uses_mocked_backend(self, client, monkeypatch):
        calls = []

        def fake_run_bring_sync(action, items_file=None, extra_args=None):
            calls.append((action, items_file, extra_args))
            if action == "set_list":
                return {"success": True}
            if action == "pull":
                return {
                    "items": [{"name": "Apples", "spec": "", "status": "to_buy"}],
                    "completed": [],
                }
            raise AssertionError(f"Unexpected action: {action}")

        monkeypatch.setattr(bring_routes, "_run_bring_sync", fake_run_bring_sync)

        response = client.post(
            "/bring/set-list",
            data={"list_uuid": "uuid-1", "list_name": "Weekend Groceries"},
        )

        assert response.status_code == 200
        assert b"Weekend Groceries" in response.data
        assert b"Apples" in response.data
        assert calls == [
            ("set_list", None, ["uuid-1", "Weekend Groceries"]),
            ("pull", None, None),
        ]

    def test_complete_and_remove_bring_item_with_slash_in_name(self, client, monkeypatch, tmp_path):
        calls = []

        def fake_run_bring_sync(action, items_file=None, extra_args=None):
            if action in {"complete", "remove"}:
                with open(items_file, "r", encoding="utf-8") as handle:
                    payload = handle.read().strip()
                calls.append((action, payload))
                return {"success": True}
            raise AssertionError(f"Unexpected action: {action}")

        monkeypatch.setattr(bring_routes, "_run_bring_sync", fake_run_bring_sync)
        monkeypatch.setattr(bring_routes, "SCRIPT_DIR", str(tmp_path))

        with client.session_transaction() as session:
            session["bring_state"] = {
                "items": [{"name": "Milk/2%", "spec": "", "status": "to_buy"}],
                "completed": [],
                "list_name": "Groceries",
                "list_uuid": "list-123",
                "available_lists": [],
                "local_additions": [],
                "status": "Synced",
            }

        complete_response = client.post("/bring/complete", data={"item_name": "Milk/2%"})
        assert complete_response.status_code == 200
        assert calls[0] == ("complete", "Milk/2%")

        remove_response = client.post("/bring/remove", data={"item_name": "Milk/2%"})
        assert remove_response.status_code == 200
        assert calls[1] == ("remove", "Milk/2%")


# ── Calendar background jobs ─────────────────────


class TestCalendarSyncJobBackend:
    """Test _run_calendar_sync_job and _run_calendar_delete_job directly."""

    def test_run_sync_job_marks_synced_on_success(self, tmp_path, monkeypatch):
        from routes.tasks import _run_calendar_sync_job
        from services.calendar_service import CalendarService

        log_dir = str(tmp_path)
        store = task_routes.TaskStore(log_dir)
        store.add_task(
            "Prepare slides",
            "Time Sensitive",
            due_date=date.today().isoformat(),
            due_time="11:00",
        )
        task_id = int(store.tasks.iloc[-1]["id"])

        def fake_runner(script):
            if "calendarNames" in script:
                return "Task Tracker"
            return "evt-synced-1"

        monkeypatch.setattr(
            task_routes,
            "CalendarService",
            lambda log_dir: CalendarService(log_dir, runner=fake_runner),
        )

        _run_calendar_sync_job(log_dir, task_id, "Task Tracker")

        fresh = task_routes.TaskStore(log_dir)
        task = fresh.get_task(task_id)
        assert task["calendar_sync_state"] == "synced"
        assert task["calendar_event_id"] == "evt-synced-1"

    def test_run_sync_job_marks_error_on_failure(self, tmp_path, monkeypatch):
        from routes.tasks import _run_calendar_sync_job
        from services.calendar_service import CalendarService

        log_dir = str(tmp_path)
        store = task_routes.TaskStore(log_dir)
        store.add_task(
            "Prepare slides",
            "Time Sensitive",
            due_date=date.today().isoformat(),
        )
        task_id = int(store.tasks.iloc[-1]["id"])

        def failing_runner(script):
            raise RuntimeError("Calendar.app is not running.")

        monkeypatch.setattr(
            task_routes,
            "CalendarService",
            lambda log_dir: CalendarService(log_dir, runner=failing_runner),
        )

        _run_calendar_sync_job(log_dir, task_id, "Task Tracker")

        fresh = task_routes.TaskStore(log_dir)
        task = fresh.get_task(task_id)
        assert task["calendar_sync_state"] == "error"
        assert "Calendar.app is not running" in str(task["calendar_last_error"])

    def test_run_sync_job_skips_non_time_sensitive_tasks(self, tmp_path):
        from routes.tasks import _run_calendar_sync_job

        log_dir = str(tmp_path)
        store = task_routes.TaskStore(log_dir)
        store.add_task("Regular task", "Personal")
        task_id = int(store.tasks.iloc[-1]["id"])

        # Should complete without touching calendar or raising
        _run_calendar_sync_job(log_dir, task_id, "Task Tracker")

        fresh = task_routes.TaskStore(log_dir)
        task = fresh.get_task(task_id)
        assert task["calendar_sync_state"] == "none"

    def test_run_delete_job_does_not_raise_on_failure(self, tmp_path, monkeypatch):
        from routes.tasks import _run_calendar_delete_job
        from services.calendar_service import CalendarService

        log_dir = str(tmp_path)

        def failing_runner(script):
            raise RuntimeError("event not found")

        monkeypatch.setattr(
            task_routes,
            "CalendarService",
            lambda log_dir: CalendarService(log_dir, runner=failing_runner),
        )

        # Must not raise even though the calendar operation fails
        _run_calendar_delete_job(log_dir, "Task Tracker", "evt-ghost-999")


# ── Analytics routes ─────────────────────────────


class TestAnalyticsRoutes:
    def test_task_history_chart(self, client):
        r = client.get("/analytics/task-history?range=2weeks")
        assert r.status_code == 200
        assert r.content_type == "image/png"

    def test_workout_history_chart(self, client):
        r = client.get("/analytics/workout-history?range=2weeks")
        assert r.status_code == 200
        assert r.content_type == "image/png"

    def test_different_ranges(self, client):
        for rng in ["2weeks", "2months", "6months"]:
            r = client.get(f"/analytics/task-history?range={rng}")
            assert r.status_code == 200
