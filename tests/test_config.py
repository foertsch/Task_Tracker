"""Tests for runtime configuration helpers."""

from __future__ import annotations

import importlib


def test_resolve_log_dir_prefers_env_override(monkeypatch, tmp_path):
    custom = tmp_path / "custom-logs"
    monkeypatch.setenv("TASK_TRACKER_LOG_DIR", str(custom))

    import config

    reloaded = importlib.reload(config)

    assert reloaded.LOG_DIR == str(custom)


def test_resolve_log_dir_falls_back_to_repo_logs_when_no_history_exists(monkeypatch, tmp_path):
    legacy = tmp_path / "scripts" / "logs"
    legacy.mkdir(parents=True)
    repo_logs = tmp_path / "logs"

    monkeypatch.delenv("TASK_TRACKER_LOG_DIR", raising=False)
    monkeypatch.setattr("config.BASE_DIR", str(tmp_path), raising=False)
    monkeypatch.setattr("config.SCRIPT_DIR", str(tmp_path / "scripts"), raising=False)
    monkeypatch.setattr("config.LEGACY_LOG_DIR", str(legacy), raising=False)

    from config import _resolve_log_dir

    assert _resolve_log_dir() == str(repo_logs)


def test_resolve_log_dir_prefers_history_rich_store(monkeypatch, tmp_path):
    repo_logs = tmp_path / "logs"
    repo_logs.mkdir()
    (repo_logs / "tasks_2026-04-09.csv").write_text("id,task\n", encoding="utf-8")

    rich = tmp_path / "cloud" / "Task_Tracker" / "scripts" / "logs"
    rich.mkdir(parents=True)
    for name in [
        "tasks_2026-01-01.csv",
        "tasks_2026-01-02.csv",
        "subtasks_2026-01-02.csv",
        "workouts_2026-01-02.csv",
    ]:
        (rich / name).write_text("x\n", encoding="utf-8")

    monkeypatch.delenv("TASK_TRACKER_LOG_DIR", raising=False)
    monkeypatch.setattr("config.BASE_DIR", str(tmp_path), raising=False)
    monkeypatch.setattr("config.SCRIPT_DIR", str(tmp_path / "scripts"), raising=False)
    monkeypatch.setattr("config.LEGACY_LOG_DIR", str(tmp_path / "scripts" / "logs"), raising=False)
    monkeypatch.setattr("config.HOME_LOG_DIR", str(tmp_path / ".tasktracker_logs"), raising=False)
    monkeypatch.setattr(
        "config._candidate_log_dirs",
        lambda: [str(tmp_path / "scripts" / "logs"), str(tmp_path / ".tasktracker_logs"), str(repo_logs), str(rich)],
        raising=False,
    )

    from config import _resolve_log_dir

    assert _resolve_log_dir() == str(rich)


def test_resolve_backup_dir_prefers_env_override(monkeypatch, tmp_path):
    backup = tmp_path / "backup-logs"
    monkeypatch.setenv("TASK_TRACKER_BACKUP_DIR", str(backup))

    import config

    reloaded = importlib.reload(config)

    assert reloaded.BACKUP_DIR == str(backup)
