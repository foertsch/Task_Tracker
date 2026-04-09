#!/bin/bash
# Task Tracker Setup Script
# Run this after cloning the repository

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
. "$SCRIPT_DIR/scripts/env.sh"

echo "Task Tracker Setup"
echo "=================="
echo ""

INSTALL_DEV=0
if [[ "${1:-}" == "--dev" ]]; then
    INSTALL_DEV=1
fi

echo "1. Checking for Python 3..."
PYTHON=$(find_system_python)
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
echo "2. Creating repo-local virtual environment and installing dependencies..."
VENV_PYTHON=$(ensure_repo_venv "$SCRIPT_DIR" "$INSTALL_DEV")
echo "   Using: $VENV_PYTHON"
echo "   Done"

echo ""
echo "3. Setting script permissions..."
chmod +x scripts/startup.sh
chmod +x "Task Tracker.app/Contents/MacOS/Task Tracker"
chmod +x .githooks/pre-push 2>/dev/null || true
if git rev-parse --git-dir >/dev/null 2>&1; then
    git config core.hooksPath .githooks || true
fi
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
echo "  - Or run: ./.venv/bin/python app.py"
if [[ $INSTALL_DEV -eq 1 ]]; then
    echo "  - Browser smoke tests are ready"
else
    echo "  - For browser smoke tests later, run: ./setup.sh --dev"
fi
echo "========================================"
