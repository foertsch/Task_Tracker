"""Integration tests for Flask routes."""

from __future__ import annotations

import os
import tempfile

import pytest

from app import create_app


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
