#!/bin/bash

# Remove the .desktop entry
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_FILE="$APPS_DIR/audiobridge.desktop"

if [ -f "$DESKTOP_FILE" ]; then
    rm "$DESKTOP_FILE"
    echo "Removed desktop entry: $DESKTOP_FILE"
else
    echo "No desktop entry found to remove."
fi

# Refresh desktop database if command exists
if command -v update-desktop-database &> /dev/null; then
    update-desktop-database "$APPS_DIR"
fi

echo "AudioBridge shortcut has been removed!"
