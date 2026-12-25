# KaliOS — Sonoma Edition · User Guide

## What Is KaliOS — Sonoma Edition?
A lightweight, macOS Sonoma-inspired dark glassmorphic customization layer for **Kali Linux XFCE 4.20 (X11)** that keeps all Kali security tools and applications completely intact.

## Core Desktop Components
- **Dynamic Island (top-center):** Live clock, date, Wi-Fi, Bluetooth, audio, battery, notifications, and 4 expandable tabs (Overview, System, Network, Media). Scroll on the pill to adjust volume; right-click for menu.
- **Top-Right Status Pill:** Compact live status + clickable workspace dots (`1..N`) that launch the frosted **Control Center** (`?` = Shortcuts Cheat-Sheet, `◐` = Amber / Follow Wallpaper accent).
- **Liquid Glass Dock (bottom-center):** Floating macOS-style dock with wave magnification, launch bounce, running-app dots, and synchronized auto-hide with top panels.
- **Task View & App Exposé:** Full-screen glassmorphic window overview with async previews, search (`Ctrl+F`), and active-app Exposé filtering.
- **Touchpad Gestures (3- & 4-Finger):**
  - 3-finger Up: Task View · Down: Show Desktop · Left/Right: Switch Workspace
  - 4-finger Up: Mission Control · Down: App Exposé · Left/Right: Switch Workspace
- **Keyboard Shortcuts:** `Super+Tab` (Task View), `Super+D` (Show Desktop), `Super+A` (Control Center), `Ctrl+Alt+Left/Right` (Workspaces), `Super+Left/Right/Up` (Tile/Maximize), `Esc` (Dismiss).

## Common Commands
```bash
bash scripts/start.sh          # Start KaliOS daemons
bash scripts/restart.sh        # Restart interface cleanly
bash scripts/stop.sh           # Stop KaliOS daemons
bash scripts/process_audit.sh  # Verify 6 core daemons & 0 duplicates
bash scripts/backup.sh         # Create SHA-256 verified config backup
python3 -m settings_app.main   # Open KaliOS Settings (live IPC reload)
```

## Troubleshooting & Recovery
- If something misbehaves, run `bash scripts/restart.sh` or inspect `/run/user/1000/kalios-sonoma/*.log`.
- Full restore instructions live in [RESTORE.md](RESTORE.md) and [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
- To uninstall, run `bash uninstall.sh`.
