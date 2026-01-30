#!/bin/bash
# Setup iCloud Sync - Run this on a new device to sync logs via iCloud
# Prerequisites: iCloud Drive must be enabled and synced

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOGS_DIR="$SCRIPT_DIR/logs"
ICLOUD_LOGS=~/Library/Mobile\ Documents/com~apple~CloudDocs/TaskTracker_logs

echo "Setting up iCloud Sync for Task Tracker..."
echo ""

# Check if iCloud Drive exists
if [[ ! -d ~/Library/Mobile\ Documents/com~apple~CloudDocs ]]; then
    echo "✗ iCloud Drive not found!"
    echo "  Please enable iCloud Drive in System Settings > Apple ID > iCloud"
    exit 1
fi

# Check if iCloud logs folder exists (synced from another device)
if [[ -d "$ICLOUD_LOGS" ]]; then
    echo "✓ Found existing iCloud logs folder (synced from another device)"

    # If local logs exists and is not a symlink, back it up
    if [[ -d "$LOGS_DIR" && ! -L "$LOGS_DIR" ]]; then
        BACKUP="$SCRIPT_DIR/logs_local_backup_$(date +%Y%m%d)"
        echo "  Backing up local logs to: $BACKUP"
        mv "$LOGS_DIR" "$BACKUP"
    elif [[ -L "$LOGS_DIR" ]]; then
        echo "  Removing existing symlink..."
        rm "$LOGS_DIR"
    fi

    echo "  Creating symlink to iCloud..."
    ln -s "$ICLOUD_LOGS" "$LOGS_DIR"

    echo ""
    echo "========================================"
    echo "iCloud Sync setup complete!"
    echo "Your logs are now synced via iCloud."
    echo "========================================"
else
    echo "✗ No iCloud logs folder found."
    echo ""
    echo "If this is your first device:"
    echo "  The logs will be set up when you first run the app."
    echo ""
    echo "If you have another device with Task Tracker:"
    echo "  1. Make sure iCloud Drive is fully synced"
    echo "  2. Wait for TaskTracker_logs folder to appear in iCloud Drive"
    echo "  3. Run this script again"
    exit 1
fi
