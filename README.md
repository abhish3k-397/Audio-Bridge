# AudioBridge

A GTK 4 application to output audio to multiple devices simultaneously (Bluetooth, 3.5mm jack, USB Type-C, HDMI) by creating a virtual combined audio sink on Linux using PulseAudio / PipeWire.

## Features

- Combine 2+ audio output devices into one
- Individual per-device volume controls
- Set default audio device with one click
- PipeWire and PulseAudio support
(Basically this will allow you to output the same audio into multiple devices blutoooth + wired 3.5mm + wired type C like that by creating a custom audio sink)

## Prerequisites

Install the required packages for your distro:
(the install.sh script auto installs these if not avilable but if it fails then install manually)

- **Ubuntu / Debian**: `sudo apt install python3-gi gir1.2-gtk-4.0 pulseaudio-utils`
- **Fedora**: `sudo dnf install python3-gobject gtk4 pulseaudio-utils`
- **Arch Linux**: `sudo pacman -S python-gobject gtk4 libpulse`
- **openSUSE**: `sudo zypper install python3-gobject gtk4 pulseaudio-utils`

## Installation

```bash
git clone https://github.com/abhish3k-397/Audio-Bridge.git
cd Audio-Bridge
chmod +x install.sh
./install.sh
```

Launch **AudioBridge** from your application menu or run:
```bash
python3 audiobridge.py
```

## Uninstallation

```bash
./uninstall.sh
```

## License

[MIT](LICENSE)
