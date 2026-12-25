# Closure Phase 4 — Testing Inventory & Test Plan

**Date:** 2026-12-25 +05:30  
**Scope:** Only actually implemented features on Kali Linux Rolling / XFCE 4.20 / X11 (`1366×768`).

## Features in Scope (Implemented)
1. Liquid Glass Dock (`dock/liquid_dock.py`)
2. Dynamic Island (`dynamic_island/`)
3. Top-Right Status Pill (`control_center/status_pill.py`)
4. Control Center / Quick Settings (`control_center/main.py`)
5. Task View (`task_view/`)
6. Three-finger `evdev` gesture daemon (`gestures/evdev_daemon.py`)
7. Workspace switching & XFWM4 shortcuts (`xfce4-keyboard-shortcuts`, `xfwm4`)
8. App Launcher (`Launchpad` / `All apps`)
9. Picom v13 Compositor & Performance Profiles (`compositor/`)
10. Shake Cursor overlay (`cursor_scaler/shake_cursor.py`)
11. KaliOS Settings App (`settings_app/main.py`)
12. Startup, PID guards, 180s overlay idle reap, backup/recovery (`scripts/`)
13. GTK 3/4 / Qt5/6 / XFCE theme & icon consistency
14. Security & network listener integrity

## Explicitly Out of Scope (Not Implemented / Unavailable)
- Hot corners (not implemented)
- External display hot-plug (`HDMI-1`, `DP-1..4` disconnected)
- Suspend/resume & reboot/logout (destructive to active session → marked `NOT TESTED`)
- Plank (not installed; replaced by `liquid_dock.py`)
- Optional `top_bar/bar.py` (`enabled: false` by default; syntax/import check only)

## Test Categories
- **Automated unit/integration tests:** `python3 -m unittest discover -s tests -v`
- **Cross-component live IPC tests:** Trio sync, Dynamic Island rapid tabs, Task View open/close, Control Center open/close
- **Controlled recovery tests:** Corrupt config recovery in temp dir, single optional daemon restart (`status_pill`, `gesture_daemon`), `compositor_check.sh`, `diagnostics.sh`, `process_audit.sh`
- **Security & integrity checks:** `ss -tulpn`, SUID/root autostart audit, config/socket permissions, Kali security tools presence, secret scan
- **Performance regression:** Per-process RSS, core 6-daemon total vs Phase 3/Phase 1 (`415.4 MB`), zombie count, runtime logs
