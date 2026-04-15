"""Task Tracker — Flask application entry point."""

from __future__ import annotations

import os
import signal
from pathlib import Path

from flask import Flask

from config import BACKUP_DIR, DEBUG, ENABLE_AUTO_SHUTDOWN, HOST, LOG_DIR, PORT


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["LOG_DIR"] = LOG_DIR
    app.config["BACKUP_DIR"] = BACKUP_DIR
    app.config["ENABLE_AUTO_SHUTDOWN"] = ENABLE_AUTO_SHUTDOWN

    static_dir = Path(app.static_folder)
    asset_versions = {}
    for rel_path in ("css/styles.css", "js/app.js"):
        asset_path = static_dir / rel_path
        try:
            asset_versions[rel_path] = int(asset_path.stat().st_mtime)
        except OSError:
            asset_versions[rel_path] = 0

    @app.context_processor
    def inject_asset_version():
        return {
            "asset_version": lambda rel_path: asset_versions.get(rel_path, 0),
            "data_storage_path": app.config["LOG_DIR"],
            "backup_storage_path": app.config.get("BACKUP_DIR"),
        }

    # Register blueprints
    from routes.tasks import tasks_bp
    app.register_blueprint(tasks_bp)

    from routes.workouts import workouts_bp
    app.register_blueprint(workouts_bp)

    from routes.analytics import analytics_bp
    app.register_blueprint(analytics_bp)

    from routes.bring import bring_bp
    app.register_blueprint(bring_bp)

    from routes.daily_plan import daily_plan_bp
    app.register_blueprint(daily_plan_bp)

    # Secret key for Flask sessions (Bring! state)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", "task-tracker-local-dev-key")

    if app.config["ENABLE_AUTO_SHUTDOWN"]:
        # Optional shutdown endpoint for inactivity handling.
        @app.route("/shutdown", methods=["POST"])
        def shutdown():
            os.kill(os.getpid(), signal.SIGTERM)
            return "Shutting down...", 200

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host=HOST, port=PORT, debug=DEBUG)
