#!/usr/bin/env bash
# Task Tracker Startup Script
# Auto-detects its location - works from any directory
set -uo pipefail

# Find the script's directory (repo root is one level up)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

config_file="$HOME/.tasktracker_config"
selected_dir=""

# Find Rscript dynamically
find_rscript() {
    for path in \
        "/usr/local/bin/Rscript" \
        "/opt/homebrew/bin/Rscript" \
        "/usr/bin/Rscript" \
        "$(which Rscript 2>/dev/null)"
    do
        if [[ -x "$path" ]]; then
            echo "$path"
            return 0
        fi
    done
    return 1
}

RSCRIPT=$(find_rscript)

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

app_script=""
if [[ -f "scripts/2_12_25_base_functionality.R" ]]; then
    app_script="scripts/2_12_25_base_functionality.R"
elif [[ -f "2_12_25_base_functionality.R" ]]; then
    app_script="2_12_25_base_functionality.R"
fi

PORT=7463
PID_FILE="$HOME/.tasktracker.pid"

# Kill any existing process on the port
if lsof -ti:$PORT >/dev/null 2>&1; then
    printf 'Stopping existing app on port %s...\n' "$PORT"
    lsof -ti:$PORT | xargs kill -9 2>/dev/null
    sleep 1
fi

if [[ -n "$app_script" ]]; then
    if [[ -n "$RSCRIPT" ]]; then
        printf 'Starting Shiny app: %s\n' "$app_script"
        printf 'App will be available at: http://127.0.0.1:%s\n' "$PORT"
        # Use --vanilla for faster startup (skip .Rprofile)
        "$RSCRIPT" --vanilla -e "shiny::runApp('$app_script', port = $PORT, host = '127.0.0.1', launch.browser = TRUE)" &
        R_PID=$!
        echo "$R_PID" > "$PID_FILE"
        wait "$R_PID"
        exit_code=$?
        rm -f "$PID_FILE"
        if [[ $exit_code -eq 0 ]]; then
            printf 'Shiny app closed successfully.\n'
        else
            printf '\n=== ERROR ===\n'
            printf 'Shiny app failed to start or encountered an error.\n'
            printf 'Common causes:\n'
            printf '  - Missing R packages (run: Rscript scripts/install_packages.R)\n'
            printf '  - Error in the R script itself\n'
            printf 'Press Enter to close...\n'
            read -r
            exit 1
        fi
    else
        printf 'Rscript not found. Please install R from https://www.r-project.org/\n'
        printf 'Press Enter to close...\n'
        read -r
        exit 1
    fi
else
    printf 'Shiny app script not found.\n'
    printf 'Looked for: scripts/2_12_25_base_functionality.R\n'
    printf 'Press Enter to close...\n'
    read -r
    exit 1
fi
