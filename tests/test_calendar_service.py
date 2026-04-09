"""Tests for the Calendar.app service layer."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from services.calendar_service import (
    DEFAULT_CALENDAR_NAME,
    CalendarService,
)


class TestCalendarService:
    def test_get_calendar_choices_includes_task_tracker_first(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: "Work\nHome")
        choices = service.get_calendar_choices()
        assert choices[0].name == DEFAULT_CALENDAR_NAME
        assert [choice.name for choice in choices[1:]] == ["Home", "Work"]

    def test_event_window_defaults_date_only_tasks_to_nine_am(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: "")
        start_at, end_at = service._event_window_for_task({"due_date": "2026-03-24", "due_time": ""})
        assert start_at == datetime(2026, 3, 24, 9, 0)
        assert end_at == datetime(2026, 3, 24, 10, 0)

    def test_event_window_uses_explicit_due_time(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: "")
        start_at, end_at = service._event_window_for_task({"due_date": "2026-03-24", "due_time": "14:30"})
        assert start_at == datetime(2026, 3, 24, 14, 30)
        assert end_at == datetime(2026, 3, 24, 15, 30)

    def test_sync_task_logs_created_event(self, tmp_log_dir):
        scripts = []

        def runner(script: str) -> str:
            scripts.append(script)
            if "calendarNames" in script:
                return "Task Tracker"
            return "event-123"

        service = CalendarService(tmp_log_dir, runner=runner)
        synced = service.sync_task(
            {"id": 7, "task": "Prepare slides", "due_date": "2026-03-24", "due_time": "11:15"},
            "Task Tracker",
        )

        assert synced.event_id == "event-123"
        assert synced.calendar_name == "Task Tracker"
        assert service.sync_log_path.exists()
        with service.sync_log_path.open("r", encoding="utf-8") as handle:
            record = json.loads(handle.readline())
        assert record["action"] == "create_event"
        assert record["status"] == "success"
        assert record["task_id"] == 7
        assert record["event_id"] == "event-123"
        assert len(scripts) == 2
        assert "make new event at end of events" in scripts[1]
        assert "make new display alarm at end of display alarms" in scripts[1]
        assert "trigger interval:-30" in scripts[1]
        assert "trigger interval:-5" in scripts[1]
        assert "set month of startDate to March" in scripts[1]
        assert "set hours of startDate to 11" in scripts[1]

    def test_list_calendars_logs_error(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: (_ for _ in ()).throw(RuntimeError("calendar unavailable")))
        with pytest.raises(RuntimeError, match="calendar unavailable"):
            service.list_calendars()

        with service.sync_log_path.open("r", encoding="utf-8") as handle:
            record = json.loads(handle.readline())
        assert record["action"] == "list_calendars"
        assert record["status"] == "error"

    def test_run_osascript_surfaces_stderr(self, tmp_log_dir, monkeypatch):
        class FakeCompletedProcess:
            def __init__(self):
                self.returncode = 1
                self.stdout = ""
                self.stderr = "Calendar got an error"

        monkeypatch.setattr(
            "services.calendar_service.subprocess.run",
            lambda *args, **kwargs: FakeCompletedProcess(),
        )

        with pytest.raises(RuntimeError, match="Calendar got an error"):
            CalendarService(tmp_log_dir)._run_osascript("return 1")

    def test_list_calendars_uses_short_lived_cache(self, tmp_log_dir):
        calls = []

        def runner(script: str) -> str:
            calls.append(script)
            return "Work\nHome"

        service = CalendarService(tmp_log_dir, runner=runner)
        first = service.list_calendars()
        second = service.list_calendars()

        assert [calendar.name for calendar in first] == ["Home", "Work"]
        assert [calendar.name for calendar in second] == ["Home", "Work"]
        assert len(calls) == 1

    def test_list_calendars_rejects_unsupported_platform_without_custom_runner(self, tmp_log_dir, monkeypatch):
        monkeypatch.setattr(CalendarService, "is_supported_platform", staticmethod(lambda: False))
        monkeypatch.setattr(CalendarService, "unsupported_reason", staticmethod(lambda: "Calendar sync is currently supported on macOS only."))

        service = CalendarService(tmp_log_dir)

        with pytest.raises(RuntimeError, match="macOS only"):
            service.list_calendars()

    def test_rename_event_done_logs_success(self, tmp_log_dir):
        scripts = []
        service = CalendarService(tmp_log_dir, runner=lambda script: scripts.append(script) or "")

        service.rename_event_done("Task Tracker", "event-123", "Prepare slides")

        assert "set summary of matchedEvent to \"[Done] Prepare slides\"" in scripts[0]
        with service.sync_log_path.open("r", encoding="utf-8") as handle:
            record = json.loads(handle.readline())
        assert record["action"] == "rename_done"
        assert record["status"] == "success"

    def test_delete_event_logs_error(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: (_ for _ in ()).throw(RuntimeError("delete failed")))

        with pytest.raises(RuntimeError, match="delete failed"):
            service.delete_event("Task Tracker", "event-123")

        with service.sync_log_path.open("r", encoding="utf-8") as handle:
            record = json.loads(handle.readline())
        assert record["action"] == "delete_event"
        assert record["status"] == "error"

    def test_event_window_raises_for_malformed_due_time(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: "")
        with pytest.raises(ValueError, match="Invalid due_time"):
            service._event_window_for_task({"due_date": "2026-03-24", "due_time": "not-a-time"})

    def test_event_window_raises_for_out_of_range_time(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: "")
        with pytest.raises(ValueError, match="Invalid due_time"):
            service._event_window_for_task({"due_date": "2026-03-24", "due_time": "25:99"})

    def test_event_window_handles_empty_due_time_as_default(self, tmp_log_dir):
        service = CalendarService(tmp_log_dir, runner=lambda _: "")
        start_at, _ = service._event_window_for_task({"due_date": "2026-03-24", "due_time": None})
        assert start_at.hour == 9
        assert start_at.minute == 0

    def test_friendly_osascript_error_calendar_not_running(self):
        msg = CalendarService._friendly_osascript_error(
            "Calendar got an error: Application isn't running."
        )
        assert "Calendar.app is not running" in msg

    def test_friendly_osascript_error_permission_denied(self):
        msg = CalendarService._friendly_osascript_error(
            "osascript: OpenScripting.framework - not authorized to send Apple events to Calendar."
        )
        assert "permission" in msg.lower() or "Privacy" in msg

    def test_friendly_osascript_error_passes_through_unknown_errors(self):
        detail = "Some completely unknown error from osascript"
        assert CalendarService._friendly_osascript_error(detail) == detail

    def test_update_event_schedule_logs_success(self, tmp_log_dir):
        scripts = []
        service = CalendarService(tmp_log_dir, runner=lambda script: scripts.append(script) or "")

        service.update_event_schedule(
            "Task Tracker",
            "event-123",
            "Prepare slides",
            datetime(2026, 3, 24, 14, 0),
            datetime(2026, 3, 24, 15, 0),
        )

        assert "set start date of matchedEvent to startDate" in scripts[0]
        assert "set end date of matchedEvent to endDate" in scripts[0]
        with service.sync_log_path.open("r", encoding="utf-8") as handle:
            record = json.loads(handle.readline())
        assert record["action"] == "update_event"
        assert record["status"] == "success"
