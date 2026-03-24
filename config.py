import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_DIR = os.path.join(BASE_DIR, "scripts")
LOG_DIR = os.path.join(SCRIPT_DIR, "logs")
PORT = 7463
HOST = "127.0.0.1"
ENABLE_AUTO_SHUTDOWN = os.environ.get("TASK_TRACKER_ENABLE_AUTO_SHUTDOWN", "").lower() in {
    "1",
    "true",
    "yes",
}
