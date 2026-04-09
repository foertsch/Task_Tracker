"""Tests for staged-log push guard."""

from scripts.maintenance.check_no_personal_logs_staged import find_blocked_paths


def test_find_blocked_paths_flags_personal_log_csvs():
    blocked = find_blocked_paths([
        "logs/tasks_2026-04-09.csv",
        "logs/.gitkeep",
        "README.md",
        "Desktop/logs_real/subtasks_2026-04-09.csv",
    ])

    assert blocked == [
        "Desktop/logs_real/subtasks_2026-04-09.csv",
        "logs/tasks_2026-04-09.csv",
    ]


def test_find_blocked_paths_allows_non_data_files():
    blocked = find_blocked_paths([
        "logs/.gitkeep",
        "README.md",
        "templates/index.html",
    ])

    assert blocked == []


def test_find_blocked_paths_allows_deleted_log_cleanup():
    blocked = find_blocked_paths([
        "D\tlogs/tasks_2025-12-02.csv",
        "D\tlogs/subtasks_2025-12-03.csv",
        "M\tREADME.md",
    ])

    assert blocked == []
