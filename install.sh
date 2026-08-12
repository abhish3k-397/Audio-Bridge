#!/bin/bash
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
APP_EXEC="$DIR/audiobridge.py"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  AUDIOBRIDGE INSTALLER"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# ── 1. Detect distro and install dependencies ──
install_deps() {
    echo "[1/3] Checking dependencies..."

    local missing=0

    # Check python3
    if ! command -v python3 &> /dev/null; then missing=1; fi

    # Check pactl
    if ! command -v pactl &> /dev/null; then missing=1; fi

    # Check PyGObject + GTK4 bindings
    if ! python3 -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk" 2>/dev/null; then
        missing=1
    fi

    if [ "$missing" -eq 0 ]; then
        echo "      All dependencies satisfied."
        return 0
    fi

    echo "      Missing dependencies detected. Installing..."

    # Detect package manager and install
    if command -v apt &> /dev/null; then
        # Debian / Ubuntu / Mint / Pop!_OS
        sudo apt update -qq
        sudo apt install -y python3 python3-gi gir1.2-gtk-4.0 pulseaudio-utils
    elif command -v dnf &> /dev/null; then
        # Fedora / RHEL
        sudo dnf install -y python3 python3-gobject gtk4 pulseaudio-utils
    elif command -v pacman &> /dev/null; then
        # Arch / Manjaro / EndeavourOS
        sudo pacman -S --noconfirm --needed python python-gobject gtk4 libpulse
    elif command -v zypper &> /dev/null; then
        # openSUSE
        sudo zypper install -y python3 python3-gobject gtk4 pulseaudio-utils
    elif command -v apk &> /dev/null; then
        # Alpine
        sudo apk add python3 py3-gobject gtk4.0 pulseaudio-utils
    else
        echo ""
        echo "      ERROR: Could not detect package manager."
        echo "      Please install manually: python3, PyGObject, GTK4, pactl"
        exit 1
    fi

    echo "      Dependencies installed."
}

# ── 2. Verify installation worked ──
verify_deps() {
    echo "[2/3] Verifying..."

    local failed=""

    if ! command -v python3 &> /dev/null; then
        failed="${failed}\n      ✗ python3 — Python 3 interpreter not found"
    else
        echo "      ✓ python3"
    fi

    if ! command -v pactl &> /dev/null; then
        failed="${failed}\n      ✗ pactl — PulseAudio/PipeWire CLI tools not found (package: pulseaudio-utils / libpulse)"
    else
        echo "      ✓ pactl"
    fi

    if ! python3 -c "import gi" 2>/dev/null; then
        failed="${failed}\n      ✗ PyGObject — Python GObject bindings not found (package: python3-gi / python-gobject)"
    else
        echo "      ✓ PyGObject"
    fi

    if ! python3 -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk" 2>/dev/null; then
        failed="${failed}\n      ✗ GTK4 — GTK 4 typelib not found (package: gir1.2-gtk-4.0 / gtk4)"
    else
        echo "      ✓ GTK4"
    fi

    if [ -n "$failed" ]; then
        echo ""
        echo "      Failed dependencies:"
        echo -e "$failed"
        echo ""
        echo "      Install the missing packages listed above and re-run this script."
        exit 1
    fi

    echo "      All checks passed."
}

# ── 3. Create desktop entry ──
install_app() {
    echo "[3/3] Installing AudioBridge..."

    chmod +x "$APP_EXEC"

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

    APPS_DIR="$HOME/.local/share/applications"
    mkdir -p "$APPS_DIR"
    echo "$DESKTOP_ENTRY" > "$APPS_DIR/audiobridge.desktop"

    if command -v update-desktop-database &> /dev/null; then
        update-desktop-database "$APPS_DIR"
    fi

    echo "      Desktop shortcut created."
}

# ── Run ──
install_deps
verify_deps
install_app

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  DONE — AudioBridge is installed."
echo "  Launch from your app menu or run:"
echo "  python3 $APP_EXEC"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
