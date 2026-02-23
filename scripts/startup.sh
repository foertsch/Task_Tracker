#!/usr/bin/env bash
# Task Tracker Startup Script (Flask + HTMX version)
# Auto-detects its location - works from any directory
set -uo pipefail

# Find the script's directory (repo root is one level up)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

config_file="$HOME/.tasktracker_config"
selected_dir=""

# Find python3 dynamically
find_python() {
    for path in \
        "/usr/local/bin/python3" \
        "/opt/homebrew/bin/python3" \
        "/usr/bin/python3" \
        "$(which python3 2>/dev/null)"
    do
        if [[ -x "$path" ]]; then
            echo "$path"
            return 0
        fi
    done
    return 1
}

PYTHON=$(find_python)

# Check if we have a saved directory that still exists
if [[ -f "$config_file" ]]; then
    saved_dir="$(cat "$config_file")"
    if [[ -d "$saved_dir" ]]; then
        selected_dir="$saved_dir"
        printf 'Using saved directory: %s\n' "$selected_dir"
    else
        printf 'Saved directory no longer exists: %s\n' "$saved_dir"
        rm "$config_file"
    fi
fi

# If no saved directory, use the repo directory where this script lives
if [[ -z "$selected_dir" ]]; then
    if [[ -d "$REPO_DIR" ]]; then
        printf 'Using script location: %s\n' "$REPO_DIR"
        selected_dir="$REPO_DIR"
    fi
fi

# If still no directory (shouldn't happen), prompt for one
while [[ -z "$selected_dir" ]]; do
    if [[ "$(uname -s)" == "Darwin" ]]; then
        if input_dir="$(osascript -e 'POSIX path of (choose folder with prompt "Select the Task Tracker directory:")' 2>/dev/null)"; then
            input_dir="${input_dir%/}"
        else
            printf 'No directory selected. Please try again.\n'
            continue
        fi
    else
        read -r -p "Enter the Task Tracker directory: " input_dir
    fi

    if [[ -d "$input_dir" ]]; then
        selected_dir="$input_dir"
    else
        printf 'Directory not found: %s\n' "$input_dir"
    fi
done

# Save the selected directory for next time
echo "$selected_dir" > "$config_file"

printf 'Using directory: %s\n' "$selected_dir"
cd "$selected_dir"

PORT=7463
PID_FILE="$HOME/.tasktracker.pid"

# Kill any existing process on the port
if lsof -ti:$PORT >/dev/null 2>&1; then
    printf 'Stopping existing app on port %s...\n' "$PORT"
    lsof -ti:$PORT | xargs kill -9 2>/dev/null
    sleep 1
fi

if [[ -f "app.py" ]]; then
    if [[ -n "$PYTHON" ]]; then
        printf 'Starting Task Tracker (Flask)...\n'
        printf 'App will be available at: http://127.0.0.1:%s\n' "$PORT"

        # Open browser after a short delay
        (sleep 2 && open "http://127.0.0.1:$PORT") &

        "$PYTHON" app.py &
        APP_PID=$!
        echo "$APP_PID" > "$PID_FILE"
        wait "$APP_PID"
        exit_code=$?
        rm -f "$PID_FILE"
        if [[ $exit_code -eq 0 ]] || [[ $exit_code -eq 143 ]]; then
            printf 'Task Tracker closed successfully.\n'
        else
            printf '\n=== ERROR ===\n'
            printf 'Task Tracker failed to start or encountered an error.\n'
            printf 'Common causes:\n'
            printf '  - Missing Python packages (run: pip3 install -r requirements.txt)\n'
            printf '  - Error in app.py\n'
            printf 'Press Enter to close...\n'
            read -r
            exit 1
        fi
    else
        printf 'Python 3 not found. Please install Python from https://www.python.org/\n'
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
