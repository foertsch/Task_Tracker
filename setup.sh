#!/bin/bash
# Task Tracker Setup Script
# Run this after cloning the repository

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Task Tracker Setup"
echo "=================="
echo ""

# Find python3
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

echo "1. Checking for Python 3..."
PYTHON=$(find_python)
if [[ -n "$PYTHON" ]]; then
    PY_VERSION=$("$PYTHON" --version 2>&1)
    echo "   Found: $PYTHON ($PY_VERSION)"
else
    echo "   Python 3 not found!"
    echo ""
    echo "   Please install Python from: https://www.python.org/"
    echo "   - macOS: brew install python3"
    echo ""
    exit 1
fi

echo ""
echo "2. Installing Python dependencies..."
"$PYTHON" -m pip install -r requirements.txt
echo "   Done"

echo ""
echo "3. Setting script permissions..."
chmod +x scripts/startup.sh
chmod +x "Task Tracker.app/Contents/MacOS/Task Tracker"
echo "   Permissions set"

echo ""
echo "4. Registering app with macOS..."
touch "Task Tracker.app"
if command -v lsregister >/dev/null 2>&1; then
    lsregister -f "Task Tracker.app" 2>/dev/null || true
fi
echo "   Done"

echo ""
echo "========================================"
echo "Setup complete!"
echo ""
echo "To run Task Tracker:"
echo "  - Double-click 'Task Tracker.app'"
echo "  - Or run: python3 app.py"
echo "========================================"
