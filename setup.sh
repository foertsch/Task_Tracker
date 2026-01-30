#!/bin/bash
# Task Tracker Setup Script
# Run this after cloning the repository

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Task Tracker Setup"
echo "=================="
echo ""

# Find Rscript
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

echo "1. Checking for R installation..."
RSCRIPT=$(find_rscript)
if [[ -n "$RSCRIPT" ]]; then
    R_VERSION=$("$RSCRIPT" --version 2>&1 | head -1)
    echo "   ✓ Found: $RSCRIPT"
    echo "   $R_VERSION"
else
    echo "   ✗ R not found!"
    echo ""
    echo "   Please install R from: https://www.r-project.org/"
    echo "   - macOS: https://cran.r-project.org/bin/macosx/"
    echo "   - Or use Homebrew: brew install r"
    echo ""
    exit 1
fi

echo ""
echo "2. Installing required R packages..."
"$RSCRIPT" scripts/install_packages.R

echo ""
echo "3. Setting script permissions..."
chmod +x scripts/startup.sh
chmod +x "Task Tracker.app/Contents/MacOS/Task Tracker"
echo "   ✓ Permissions set"

echo ""
echo "4. Registering app with macOS..."
touch "Task Tracker.app"
if command -v lsregister >/dev/null 2>&1; then
    lsregister -f "Task Tracker.app" 2>/dev/null || true
fi
echo "   ✓ Done"

echo ""
echo "========================================"
echo "Setup complete!"
echo ""
echo "To run Task Tracker:"
echo "  • Double-click 'Task Tracker.app'"
echo "  • Or drag it to your Dock/Applications"
echo ""
echo "First launch may take a moment while R loads."
echo "Subsequent launches will be faster."
echo "========================================"
