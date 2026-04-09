#!/usr/bin/env bash
# Task Tracker Startup Script (Flask + HTMX version)
# Auto-detects its location - works from any directory

if [[ -z "${BASH_VERSION:-}" ]]; then
    exec /bin/bash "$0" "$@"
fi

set -uo pipefail

# Find the script's directory (repo root is one level up)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

resolve_runtime_python() {
    /bin/bash -lc '
        repo_dir="$1"
        . "$repo_dir/scripts/env.sh"
        ensure_runtime_env "$repo_dir"
    ' bash "$1"
}

STATE_DIR="$REPO_DIR/.tasktracker_state"
mkdir -p "$STATE_DIR"

preferred_state_dir="$HOME"
if [[ ! -d "$preferred_state_dir" ]] || [[ ! -w "$preferred_state_dir" ]]; then
    preferred_state_dir="$STATE_DIR"
fi

config_file="$preferred_state_dir/.tasktracker_config"
PID_FILE="$preferred_state_dir/.tasktracker.pid"
MPLCONFIGDIR="$STATE_DIR/matplotlib"
mkdir -p "$MPLCONFIGDIR"
export MPLCONFIGDIR

selected_dir="$REPO_DIR"

if [[ -f "$config_file" ]]; then
    saved_dir="$(cat "$config_file")"
    if [[ -d "$saved_dir" ]]; then
        selected_dir="$saved_dir"
        printf 'Using saved directory: %s\n' "$selected_dir"
    else
        printf 'Saved directory no longer exists: %s\n' "$saved_dir"
        rm -f "$config_file"
    fi
fi

printf 'Using directory: %s\n' "$selected_dir"
cd "$selected_dir"

if ! printf '%s\n' "$selected_dir" > "$config_file" 2>/dev/null; then
    printf 'Warning: could not persist the preferred Task Tracker directory.\n'
fi

PORT=7463

# Kill any existing process on the port
if lsof -ti:$PORT >/dev/null 2>&1; then
    printf 'Stopping existing app on port %s...\n' "$PORT"
    lsof -ti:$PORT | xargs kill -9 2>/dev/null
    sleep 1
fi

if [[ -f "app.py" ]]; then
    if PYTHON="$(resolve_runtime_python "$selected_dir")"; then
        printf 'Starting Task Tracker (Flask)...\n'
        printf 'App will be available at: http://127.0.0.1:%s\n' "$PORT"

        # Open browser after a short delay when available, but don't fail startup if this is blocked.
        if command -v open >/dev/null 2>&1; then
            (sleep 2 && open "http://127.0.0.1:$PORT" >/dev/null 2>&1 || true) &
        fi

        "$PYTHON" app.py &
        APP_PID=$!
        if ! printf '%s\n' "$APP_PID" > "$PID_FILE" 2>/dev/null; then
            printf 'Warning: could not write PID file at %s\n' "$PID_FILE"
        fi
        wait "$APP_PID"
        exit_code=$?
        rm -f "$PID_FILE"
        if [[ $exit_code -eq 0 ]] || [[ $exit_code -eq 143 ]]; then
            printf 'Task Tracker closed successfully.\n'
        else
            printf '\n=== ERROR ===\n'
            printf 'Task Tracker failed to start or encountered an error.\n'
            printf 'Common causes:\n'
            printf '  - A package install failed during startup bootstrap\n'
            printf '  - Error in app.py\n'
            printf 'Press Enter to close...\n'
            read -r
            exit 1
        fi
    else
        printf 'Could not prepare a Python runtime for Task Tracker.\n'
        printf 'If needed, install Python 3 from https://www.python.org/ and then run ./setup.sh\n'
        printf 'Press Enter to close...\n'
        read -r
        exit 1
    fi
else
    printf 'app.py not found in: %s\n' "$selected_dir"
    printf 'Press Enter to close...\n'
    read -r
    exit 1
fi
