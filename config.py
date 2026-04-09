from __future__ import annotations

import os
from glob import glob

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_DIR = os.path.join(BASE_DIR, "scripts")
LEGACY_LOG_DIR = os.path.join(SCRIPT_DIR, "logs")
HOME_LOG_DIR = os.path.expanduser("~/.tasktracker_logs")
DEFAULT_BACKUP_DIR = os.path.expanduser("~/.tasktracker_backups")


def _can_use_directory(path: str) -> bool:
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        return False
    return os.access(path, os.W_OK)


def _candidate_log_dirs() -> list[str]:
    candidates = [
        os.path.realpath(LEGACY_LOG_DIR),
        HOME_LOG_DIR,
        os.path.join(BASE_DIR, "logs"),
    ]
    candidates.extend(
        sorted(
            set(
                glob(
                    os.path.expanduser(
                        "~/Library/CloudStorage/**/Task_Tracker/scripts/logs"
                    ),
                    recursive=True,
                )
                + glob(
                    os.path.expanduser(
                        "~/Library/CloudStorage/**/Task_Tracker/logs"
                    ),
                    recursive=True,
                )
            )
        )
    )
    seen: set[str] = set()
    ordered: list[str] = []
    for path in candidates:
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        ordered.append(real)
    return ordered


def _history_score(path: str) -> tuple[int, int]:
    task_files = glob(os.path.join(path, "tasks_*.csv"))
    subtask_files = glob(os.path.join(path, "subtasks_*.csv"))
    workout_files = glob(os.path.join(path, "workouts_*.csv"))
    total_files = len(task_files) + len(subtask_files) + len(workout_files)
    newest_mtime = 0
    for file_path in task_files + subtask_files + workout_files:
        try:
            newest_mtime = max(newest_mtime, int(os.path.getmtime(file_path)))
        except OSError:
            continue
    return total_files, newest_mtime


def _resolve_log_dir() -> str:
    repo_local_fallback = os.path.join(BASE_DIR, "logs")
    configured = os.environ.get("TASK_TRACKER_LOG_DIR")
    if configured:
        return configured

    best_existing = None
    best_score = (-1, -1)
    for candidate in _candidate_log_dirs():
        if not os.path.exists(candidate):
            continue
        score = _history_score(candidate)
        if score > best_score:
            best_existing = candidate
            best_score = score

    # Prefer an existing data store with actual history over an empty fresh repo
    # checkout. This keeps long-time local installs connected to their real data.
    if best_existing and best_score[0] > 0 and _can_use_directory(best_existing):
        return best_existing

    if _can_use_directory(repo_local_fallback):
        return repo_local_fallback
    return best_existing or repo_local_fallback


def _resolve_backup_dir(log_dir: str) -> str | None:
    configured = os.environ.get("TASK_TRACKER_BACKUP_DIR")
    if configured is not None:
        configured = configured.strip()
        if not configured or configured.lower() in {"off", "none", "disabled"}:
            return None
        backup_dir = configured
    else:
        backup_dir = DEFAULT_BACKUP_DIR

    if os.path.realpath(backup_dir) == os.path.realpath(log_dir):
        return None

    if _can_use_directory(backup_dir):
        return backup_dir
    return None


LOG_DIR = _resolve_log_dir()
BACKUP_DIR = _resolve_backup_dir(LOG_DIR)
PORT = 7463
HOST = "127.0.0.1"
ENABLE_AUTO_SHUTDOWN = os.environ.get("TASK_TRACKER_ENABLE_AUTO_SHUTDOWN", "").lower() in {
    "1",
    "true",
    "yes",
}
DEBUG = os.environ.get("TASK_TRACKER_DEBUG", "").lower() in {
    "1",
    "true",
    "yes",
}
