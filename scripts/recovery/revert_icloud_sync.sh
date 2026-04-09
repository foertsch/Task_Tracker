#!/bin/bash
# Revert iCloud Sync - Run this to undo the iCloud sync setup
# This will move your logs back to local storage

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOGS_LINK="$SCRIPT_DIR/logs"
ICLOUD_LOGS=~/Library/Mobile\ Documents/com~apple~CloudDocs/TaskTracker_logs
BACKUP_DIR="$SCRIPT_DIR/logs_backup_20260130"

echo "Reverting iCloud Sync..."
echo ""

# Check if logs is a symlink
if [[ -L "$LOGS_LINK" ]]; then
    echo "1. Removing symlink..."
    rm "$LOGS_LINK"

    echo "2. Copying logs back from iCloud..."
    if [[ -d "$ICLOUD_LOGS" ]]; then
        cp -R "$ICLOUD_LOGS" "$LOGS_LINK"
        echo "   ✓ Logs copied from iCloud"
    elif [[ -d "$BACKUP_DIR" ]]; then
        echo "   iCloud folder not found, restoring from backup..."
        cp -R "$BACKUP_DIR" "$LOGS_LINK"
        echo "   ✓ Logs restored from backup"
    else
        echo "   ✗ No source found! Creating empty logs folder..."
        mkdir -p "$LOGS_LINK"
    fi

    echo ""
    echo "3. Cleaning up..."

    # Ask before deleting iCloud folder
    read -p "Delete iCloud folder? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf "$ICLOUD_LOGS"
        echo "   ✓ iCloud folder deleted"
    else
        echo "   Kept iCloud folder at: $ICLOUD_LOGS"
    fi

    # Ask before deleting backup
    if [[ -d "$BACKUP_DIR" ]]; then
        read -p "Delete local backup? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            rm -rf "$BACKUP_DIR"
            echo "   ✓ Backup deleted"
        else
            echo "   Kept backup at: $BACKUP_DIR"
        fi
    fi

    echo ""
    echo "========================================"
    echo "Revert complete! Logs are now stored locally."
    echo "========================================"
else
    echo "logs is not a symlink - nothing to revert."
    echo "Current logs location: $LOGS_LINK"
fi
