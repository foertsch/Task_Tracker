"""Shared test fixtures."""

import os
import tempfile

import pytest


@pytest.fixture
def tmp_log_dir():
    """Create a temporary directory for log files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def sample_tasks_csv(tmp_log_dir):
    """Write a sample tasks CSV and return the log dir path."""
    from datetime import date

    path = os.path.join(tmp_log_dir, f"tasks_{date.today()}.csv")
    with open(path, "w") as f:
        f.write('"id","task","annotation","done","created_at","completed_at"\n')
        f.write('1,"Buy groceries","Personal",FALSE,"2025-12-05 10:00",NA\n')
        f.write('2,"Review PR","Work",TRUE,"2025-12-05 11:00","2025-12-05 14:00"\n')
        f.write('3,"Send email","Official",FALSE,"2025-12-05 12:00",NA\n')
    return tmp_log_dir


@pytest.fixture
def sample_subtasks_csv(tmp_log_dir):
    """Write a sample subtasks CSV and return the log dir path."""
    from datetime import date

    path = os.path.join(tmp_log_dir, f"subtasks_{date.today()}.csv")
    with open(path, "w") as f:
        f.write('"sub_id","parent_id","title","done","created_at","completed_at"\n')
        f.write('1,1,"Milk",FALSE,"2025-12-05 10:01",NA\n')
        f.write('2,1,"Bread",TRUE,"2025-12-05 10:01","2025-12-05 13:00"\n')
    return tmp_log_dir


@pytest.fixture
def sample_workouts_csv(tmp_log_dir):
    """Write a sample workouts CSV and return the log dir path."""
    from datetime import date

    path = os.path.join(tmp_log_dir, f"workouts_{date.today()}.csv")
    with open(path, "w") as f:
        f.write('"workout_id","workout_type","notes","exercise","repetitions","set_count","duration_minutes","distance_km","calories","done","created_at","completed_at"\n')
        f.write('1,"Home workout","","Pushups",10,3,NA,NA,19.7,FALSE,"2025-12-05 08:00",NA\n')
        f.write('2,"Basketball","pickup game","",NA,0,30,NA,393.8,TRUE,"2025-12-05 18:00","2025-12-05 19:00"\n')
    return tmp_log_dir
