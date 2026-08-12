#!/bin/bash

# Ensure script is run from its own directory
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
APP_EXEC="$DIR/audiobridge.py"

# Make the python script executable
chmod +x "$APP_EXEC"

# Create the .desktop file content
DESKTOP_ENTRY="[Desktop Entry]
Version=1.0
Name=AudioBridge
Comment=Combine multiple audio outputs seamlessly
Exec=$APP_EXEC
Icon=audio-card
Terminal=false
Type=Application
Categories=AudioVideo;Audio;
"

# Install it
APPS_DIR="$HOME/.local/share/applications"
mkdir -p "$APPS_DIR"

echo "$DESKTOP_ENTRY" > "$APPS_DIR/audiobridge.desktop"

# Refresh desktop database if command exists
if command -v update-desktop-database &> /dev/null; then
    update-desktop-database "$APPS_DIR"
fi

echo "AudioBridge has been installed!"
echo "You can now find it in your application launcher."
