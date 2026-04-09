"""Calendar.app integration helpers for Task Tracker."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable


DEFAULT_CALENDAR_NAME = "Task Tracker"
DEFAULT_EVENT_HOUR = 9
DEFAULT_EVENT_DURATION_MINUTES = 60
DEFAULT_REMINDER_OFFSETS_MINUTES = (30, 5)
APPLE_MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass(frozen=True)
class CalendarInfo:
    """Basic calendar metadata exposed to the app."""

    identifier: str
    name: str


@dataclass(frozen=True)
class CalendarEvent:
    """Metadata returned after creating or updating a Calendar event."""

    event_id: str
    calendar_id: str
    calendar_name: str
    start_at: datetime
    end_at: datetime


class CalendarService:
    """Thin Calendar.app bridge with append-only sync logging."""

    _calendar_cache_by_log_dir: dict[str, tuple[float, list[CalendarInfo]]] = {}
    _calendar_cache_ttl_seconds = 20.0

    def __init__(
        self,
        log_dir: str,
        runner: Callable[[str], str] | None = None,
    ):
        self.log_dir = Path(log_dir)
        self.runner = runner or self._run_osascript
        self.sync_log_path = self.log_dir / "calendar_sync_log.jsonl"
        self._uses_system_runner = runner is None

    @staticmethod
    def is_supported_platform() -> bool:
        """Return whether native Calendar integration is available on this machine."""
        return platform.system() == "Darwin" and shutil.which("osascript") is not None

    @classmethod
    def unsupported_reason(cls) -> str:
        """Explain why Calendar integration is unavailable."""
        if platform.system() != "Darwin":
            return "Calendar sync is currently supported on macOS only."
        if shutil.which("osascript") is None:
            return "Calendar sync requires osascript, which was not found on this system."
        return ""

    def _ensure_supported(self) -> None:
        """Raise a readable error when Calendar integration is unavailable."""
        if self._uses_system_runner and not self.is_supported_platform():
            raise RuntimeError(self.unsupported_reason())

    def list_calendars(self) -> list[CalendarInfo]:
        """Return available Calendar.app calendars."""
        self._ensure_supported()
        cache_key = str(self.log_dir)
        cached = self._calendar_cache_by_log_dir.get(cache_key)
        now = time.monotonic()
        if cached and now - cached[0] <= self._calendar_cache_ttl_seconds:
            return list(cached[1])

        script = """
        tell application "Calendar"
          set calendarNames to name of every calendar
          set AppleScript's text item delimiters to linefeed
          return calendarNames as text
        end tell
        """
        try:
            raw = self.runner(script)
            calendars = []
            for name in self._parse_applescript_list(raw):
                if name:
                    calendars.append(CalendarInfo(identifier=name, name=name))

            deduped = {calendar.name: calendar for calendar in calendars}
            sorted_calendars = sorted(deduped.values(), key=lambda calendar: calendar.name.lower())
            self._calendar_cache_by_log_dir[cache_key] = (now, sorted_calendars)
            return list(sorted_calendars)
        except Exception as exc:
            self.log("list_calendars", "error", error=str(exc))
            raise

    def get_calendar_choices(self) -> list[CalendarInfo]:
        """Return available calendars plus the dedicated Task Tracker option."""
        calendars = {calendar.name: calendar for calendar in self.list_calendars()}
        calendars.setdefault(
            DEFAULT_CALENDAR_NAME,
            CalendarInfo(identifier=DEFAULT_CALENDAR_NAME, name=DEFAULT_CALENDAR_NAME),
        )
        ordered = sorted(
            (calendar for name, calendar in calendars.items() if name != DEFAULT_CALENDAR_NAME),
            key=lambda calendar: calendar.name.lower(),
        )
        return [calendars[DEFAULT_CALENDAR_NAME], *ordered]

    def ensure_calendar(self, calendar_name: str) -> CalendarInfo:
        """Return an existing calendar or create it if missing."""
        self._ensure_supported()
        for calendar in self.list_calendars():
            if calendar.name == calendar_name:
                return calendar

        script = f"""
        tell application "Calendar"
          make new calendar with properties {{name:{self._as_applescript_string(calendar_name)}}}
          return {self._as_applescript_string(calendar_name)}
        end tell
        """
        self.runner(script)
        self.log("create_calendar", "success", calendar_name=calendar_name, calendar_id=calendar_name)
        self._calendar_cache_by_log_dir.pop(str(self.log_dir), None)
        return CalendarInfo(identifier=calendar_name, name=calendar_name)

    def sync_task(self, task: dict, calendar_name: str) -> CalendarEvent:
        """Create a Calendar event for a task and return stored sync metadata."""
        self._ensure_supported()
        if not task.get("due_date"):
            raise ValueError("Time-sensitive tasks need a due date before syncing to Calendar.")

        calendar = self.ensure_calendar(calendar_name or DEFAULT_CALENDAR_NAME)
        start_at, end_at = self._event_window_for_task(task)
        event_id = self.create_event(calendar.name, task["task"], start_at, end_at)
        self.log(
            "create_event",
            "success",
            task_id=task.get("id"),
            task_title=task.get("task"),
            calendar_id=calendar.identifier,
            calendar_name=calendar.name,
            event_id=event_id,
            payload={
                "start_at": start_at.isoformat(),
                "end_at": end_at.isoformat(),
                "reminders_minutes_before": list(DEFAULT_REMINDER_OFFSETS_MINUTES),
            },
        )
        return CalendarEvent(
            event_id=event_id,
            calendar_id=calendar.identifier,
            calendar_name=calendar.name,
            start_at=start_at,
            end_at=end_at,
        )

    def create_event(
        self,
        calendar_name: str,
        title: str,
        start_at: datetime,
        end_at: datetime,
    ) -> str:
        """Create a Calendar event with the default reminder windows."""
        self._ensure_supported()
        script = f"""
        {self._applescript_date_setup("startDate", start_at)}
        {self._applescript_date_setup("endDate", end_at)}
        tell application "Calendar"
          tell calendar {self._as_applescript_string(calendar_name)}
            set newEvent to make new event at end of events with properties {{summary:{self._as_applescript_string(title)}, start date:startDate, end date:endDate}}
            tell newEvent
              make new display alarm at end of display alarms with properties {{trigger interval:-30}}
              make new display alarm at end of display alarms with properties {{trigger interval:-5}}
              return uid
            end tell
          end tell
        end tell
        """
        return self.runner(script).strip()

    def rename_event_done(self, calendar_name: str, event_id: str, title: str) -> None:
        """Rename a synced event to show that the task was completed."""
        self.set_event_title(calendar_name, event_id, f"[Done] {title}", action="rename_done")

    def restore_event_title(self, calendar_name: str, event_id: str, title: str) -> None:
        """Rename a linked event back to the plain task title."""
        self.set_event_title(calendar_name, event_id, title, action="restore_title")

    def update_event_schedule(
        self,
        calendar_name: str,
        event_id: str,
        title: str,
        start_at: datetime,
        end_at: datetime,
    ) -> None:
        """Update an existing event to match the task schedule."""
        self._ensure_supported()
        script = f"""
        {self._applescript_date_setup("startDate", start_at)}
        {self._applescript_date_setup("endDate", end_at)}
        tell application "Calendar"
          tell calendar {self._as_applescript_string(calendar_name)}
            set matchedEvent to first event whose uid is {self._as_applescript_string(event_id)}
            set summary of matchedEvent to {self._as_applescript_string(title)}
            set start date of matchedEvent to startDate
            set end date of matchedEvent to endDate
          end tell
        end tell
        """
        try:
            self.runner(script)
            self.log(
                "update_event",
                "success",
                calendar_name=calendar_name,
                event_id=event_id,
                title=title,
                payload={"start_at": start_at.isoformat(), "end_at": end_at.isoformat()},
            )
        except Exception as exc:
            self.log("update_event", "error", calendar_name=calendar_name, event_id=event_id, title=title, error=str(exc))
            raise

    def set_event_title(self, calendar_name: str, event_id: str, title: str, action: str = "update_title") -> None:
        """Update the title of an existing synced event."""
        self._ensure_supported()
        script = f"""
        tell application "Calendar"
          tell calendar {self._as_applescript_string(calendar_name)}
            set matchedEvent to first event whose uid is {self._as_applescript_string(event_id)}
            set summary of matchedEvent to {self._as_applescript_string(title)}
          end tell
        end tell
        """
        try:
            self.runner(script)
            self.log(action, "success", calendar_name=calendar_name, event_id=event_id, title=title)
        except Exception as exc:
            self.log(action, "error", calendar_name=calendar_name, event_id=event_id, title=title, error=str(exc))
            raise

    def delete_event(self, calendar_name: str, event_id: str) -> None:
        """Delete a synced Calendar event."""
        self._ensure_supported()
        script = f"""
        tell application "Calendar"
          tell calendar {self._as_applescript_string(calendar_name)}
            delete (first event whose uid is {self._as_applescript_string(event_id)})
          end tell
        end tell
        """
        try:
            self.runner(script)
            self.log("delete_event", "success", calendar_name=calendar_name, event_id=event_id)
        except Exception as exc:
            self.log("delete_event", "error", calendar_name=calendar_name, event_id=event_id, error=str(exc))
            raise

    def log(self, action: str, status: str, **payload) -> None:
        """Append a structured log line for Calendar integration actions."""
        self.log_dir.mkdir(parents=True, exist_ok=True)
        record = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "action": action,
            "status": status,
            **payload,
        }
        with self.sync_log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")

    @staticmethod
    def _event_window_for_task(task: dict) -> tuple[datetime, datetime]:
        """Compute the event window for a task using the agreed defaults."""
        due_date = datetime.fromisoformat(str(task["due_date"]).strip())
        raw_time = str(task.get("due_time", "") or "").strip()
        if raw_time:
            try:
                hours, minutes = raw_time.split(":", 1)
                start_at = due_date.replace(hour=int(hours), minute=int(minutes), second=0, microsecond=0)
            except (ValueError, TypeError) as exc:
                raise ValueError(
                    f"Invalid due_time {raw_time!r}: expected HH:MM (e.g. '14:30')"
                ) from exc
        else:
            start_at = due_date.replace(
                hour=DEFAULT_EVENT_HOUR,
                minute=0,
                second=0,
                microsecond=0,
            )
        return start_at, start_at + timedelta(minutes=DEFAULT_EVENT_DURATION_MINUTES)

    @staticmethod
    def _parse_applescript_list(raw: str) -> list[str]:
        """Parse a simple AppleScript list-ish string into values."""
        cleaned = raw.strip()
        if not cleaned:
            return []
        parts = [item.strip() for item in cleaned.replace("\r", "\n").splitlines()]
        return [item for item in parts if item]

    @staticmethod
    def _as_applescript_string(value: str) -> str:
        """Quote and escape a string for AppleScript source."""
        return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'

    @staticmethod
    def _applescript_date_setup(var_name: str, value: datetime) -> str:
        """Build locale-safe AppleScript date setup statements."""
        month_name = APPLE_MONTH_NAMES[value.month - 1]
        return (
            f"set {var_name} to current date\n"
            f"        set year of {var_name} to {value.year}\n"
            f"        set month of {var_name} to {month_name}\n"
            f"        set day of {var_name} to {value.day}\n"
            f"        set hours of {var_name} to {value.hour}\n"
            f"        set minutes of {var_name} to {value.minute}\n"
            f"        set seconds of {var_name} to {value.second}"
        )

    @staticmethod
    def _run_osascript(script: str) -> str:
        """Run AppleScript through osascript."""
        proc = subprocess.run(
            ["osascript"],
            input=script,
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            stderr = (proc.stderr or "").strip()
            stdout = (proc.stdout or "").strip()
            detail = stderr or stdout or f"osascript exited with status {proc.returncode}"
            raise RuntimeError(CalendarService._friendly_osascript_error(detail))
        return proc.stdout.strip()

    @staticmethod
    def _friendly_osascript_error(detail: str) -> str:
        """Convert raw AppleScript error text into a readable message."""
        lowered = detail.lower()
        if "application isn't running" in lowered or "-600" in detail:
            return "Calendar.app is not running. Please open Calendar and try again."
        if "not authorized" in lowered or "1743" in detail:
            return (
                "Task Tracker needs permission to access Calendar. "
                "Check System Settings > Privacy & Security > Calendar."
            )
        if "can't get" in lowered or "can't find" in lowered:
            return "The calendar or event could not be found. It may have been renamed or deleted."
        if "user canceled" in lowered or "-128" in detail:
            return "The Calendar operation was cancelled."
        return detail
