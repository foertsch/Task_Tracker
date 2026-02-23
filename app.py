"""Task Tracker — Flask application entry point."""

from __future__ import annotations

import os
import signal

from flask import Flask

from config import HOST, LOG_DIR, PORT


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["LOG_DIR"] = LOG_DIR

    # Ensure log directory exists
    os.makedirs(LOG_DIR, exist_ok=True)

    # Register blueprints
    from routes.tasks import tasks_bp
    app.register_blueprint(tasks_bp)

    from routes.workouts import workouts_bp
    app.register_blueprint(workouts_bp)

    from routes.analytics import analytics_bp
    app.register_blueprint(analytics_bp)

    from routes.bring import bring_bp
    app.register_blueprint(bring_bp)

    # Secret key for Flask sessions (Bring! state)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", "task-tracker-local-dev-key")

    # Shutdown endpoint for auto-shutdown on inactivity
    @app.route("/shutdown", methods=["POST"])
    def shutdown():
        os.kill(os.getpid(), signal.SIGTERM)
        return "Shutting down...", 200

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host=HOST, port=PORT, debug=True)
