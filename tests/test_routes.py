"""Integration tests for Flask routes."""

from __future__ import annotations

import os
import tempfile

import pytest

from app import create_app
from routes import bring as bring_routes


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

    def test_task_sections(self, client):
        r = client.get("/tasks/sections")
        assert r.status_code == 200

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
        client.post("/tasks", data={"task": "Delete me", "annotation": "Misc"})
        r = client.delete("/tasks/1")
        assert r.status_code == 200
        assert b"Delete me" not in r.data

    def test_reorder_tasks(self, client):
        client.post("/tasks", data={"task": "A", "annotation": "Personal"})
        client.post("/tasks", data={"task": "B", "annotation": "Personal"})
        r = client.post("/tasks/reorder", json={"annotation": "Personal", "ids": [2, 1]})
        assert r.status_code == 204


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
        assert b"No shortlisted subtasks." in r.data

        expanded = client.get("/tasks/1/subtasks?expanded=true")
        assert b"Important subtask" in expanded.data

    def test_toggle_shortlisted_subtask_completes_and_hides_from_shortlist(self, client):
        client.post("/tasks", data={"task": "Parent", "annotation": "Personal"})
        client.post("/tasks/1/subtasks", data={"title": "Important subtask"})
        client.post("/subtasks/1/shortlist")
        r = client.post("/subtasks/1/toggle")
        assert r.status_code == 200
        assert b"No shortlisted subtasks." in r.data

    def test_shopping_subtask_cannot_be_shortlisted(self, client):
        client.post("/tasks", data={"task": "Groceries", "annotation": "Shopping list"})
        client.post("/tasks/1/subtasks", data={"title": "Milk"})
        r = client.post("/subtasks/1/shortlist")
        assert r.status_code == 200
        assert b"No shortlisted subtasks." in r.data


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

    def test_add_basketball(self, client):
        r = client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "30",
            "notes": "pickup game",
        })
        assert r.status_code == 200
        assert b"Basketball" in r.data

    def test_toggle_workout(self, client):
        client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "30",
        })
        r = client.post("/workouts/1/toggle")
        assert r.status_code == 200

    def test_delete_workout(self, client):
        client.post("/workouts", data={
            "workout_type": "Basketball",
            "duration": "30",
        })
        r = client.delete("/workouts/1")
        assert r.status_code == 200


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
