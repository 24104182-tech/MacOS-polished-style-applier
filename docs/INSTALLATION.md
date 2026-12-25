# Installation & Reproduction Guide

## 1. Supported Environment

- **OS:** Kali GNU/Linux Rolling (`2026.4` verified)
- **Desktop:** XFCE `4.20` on **X11** (`DISPLAY=:0.0`)
- **Python:** `3.11+` (`3.14` verified)
- **Privilege rule:** Run all UI and installer commands as your **normal user** (never run KaliOS UI as `root`; `sudo` is only for `apt` packages).

## 2. Verified System Packages (Exact Versions on Reference Host)

```bash
sudo apt update && sudo apt install -y \
  picom xfce4-appfinder xfce4-notifyd xfce4-session xfwm4 \
  python3 python3-gi python3-cairo python3-evdev \
  gir1.2-gtk-3.0 gir1.2-wnck-3.0 \
  brightnessctl network-manager bluez pipewire wireplumber \
  libinput-tools xinput x11-utils imagemagick
```

Verified installed versions (`dpkg-query`):
- `picom: 13-1+b1`, `xfwm4: 4.20.0-1`, `xfce4-panel: 4.20.8-2`, `xfce4-appfinder: 4.20.0-2`, `xfce4-notifyd: 0.9.7-2`, `xfce4-session: 4.20.4-1`
- `python3: 3.14.8-1`, `python3-gi: 3.58.1-1+b1`, `python3-cairo: 1.29.2-1`, `python3-evdev: 2.0.0-1+b1`
- `gir1.2-gtk-3.0: 3.24.52-3`, `gir1.2-wnck-3.0: 43.3-1+b2`
- `brightnessctl: 0.5.1-3.1`, `network-manager: 1.58.1-1+b1`, `bluez: 5.88-1+b1`, `pipewire: 1.6.12-1`, `wireplumber: 0.5.19-1`
- `libinput-tools: 1.32.0-1`, `xinput: 1.6.4-1`, `x11-utils: 7.7+7`, `imagemagick: 8:7.1.2.35+dfsg1-2+b1`

*(Note: `plank` and `touchegg` are not required — `dock/liquid_dock.py` and `gestures/evdev_daemon.py` replace them natively.)*

## 3. Touchpad Gesture Permissions

To allow `gestures/evdev_daemon.py` to read `/dev/input/event*` without root:

```bash
sudo usermod -aG input "$USER"
```

Log out and back in once for the `input` group to apply.

## 4. Theme & Icon Assets

Expected user-level theme directories on reference host:
- GTK theme: `~/.themes/WhiteSur-Dark-blue` (plus `-hdpi` / `-xhdpi` variants)
- Icons & cursors: `~/.local/share/icons/WhiteSur-dark`, `WhiteSur`, `WhiteSur-cursors`
- Font: `Inter` (`/usr/share/fonts/opentype/inter/`)

If WhiteSur is absent, KaliOS automatically falls back to `Kali-Dark` / `Flat-Remix-Blue-Dark` (configured in `config/default_config.json`).

## 5. Project Setup & Verification

```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
chmod +x install.sh uninstall.sh update.sh scripts/*.sh
./scripts/backup.sh                                      # Back up existing configs first
python3 -m compositor.compatibility --profile balanced   # Generate Picom v13 config & restart
./scripts/start.sh                                       # Launch all core KaliOS daemons
```

### Post-Install Verification Checklist

```bash
./scripts/compositor_check.sh                            # Expect: 1 picom, xfwm4 use_compositing=false
./scripts/process_audit.sh                               # Expect: duplicate issues: 0
./scripts/gesture_check.sh                               # Expect: touchpad_detected=true, readable=true
python3 -m unittest discover -s tests -v                 # Expect: 22/22 OK
```

See also: [CONFIGURATION.md](CONFIGURATION.md), [BACKUP.md](BACKUP.md), [RESTORE.md](RESTORE.md).
