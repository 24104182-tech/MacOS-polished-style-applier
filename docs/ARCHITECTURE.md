# System Architecture

## 1. Platform Stack (Verified)

| Layer | Active Component | Version / Details |
| :--- | :--- | :--- |
| **OS** | Kali GNU/Linux Rolling | `2026.4` (`Linux 7.2.15+kali-amd64`) |
| **Display Server** | X11 | `DISPLAY=:0.0`, `eDP-1` `1366×768 @ 59.99 Hz` |
| **Desktop Environment** | XFCE | `4.20` (`xfce4-session 4.20.4-1`, `xfce4-panel 4.20.8-2` retired when Liquid Dock active) |
| **Window Manager** | XFWM4 | `4.20.0-1` (`use_compositing = false`, `O\|HMC`, `Windows-10` theme) |
| **Compositor** | Picom | `13-1+b1` (`glx`, `vsync = true`, `use-damage = true`, scoped `dual_kawase` blur) |
| **UI Toolkit** | Python + GTK 3.0 + Cairo | Python `3.14.8-1` (`3.14.10` runtime), GTK `3.24.52`, `gir1.2-wnck-3.0 43.3-1+b2` |
| **Audio** | PipeWire + WirePlumber | `pipewire 1.6.12-1`, `wireplumber 0.5.19-1` (`wpctl` / `pactl`) |
| **Networking / BT** | NetworkManager / BlueZ | `network-manager 1.58.1-1+b1`, `bluez 5.88-1+b1` |
| **Notifications** | `xfce4-notifyd` | `0.9.7-2` |
| **App Launcher** | `xfce4-appfinder` | `4.20.0-2` (standalone fallback when `xfce4-panel` retired) |

## 2. Core KaliOS Components & Dependencies

| Component | Entry Point | Role | IPC Socket (`$XDG_RUNTIME_DIR/kalios-sonoma/`) | Key Interactions |
| :--- | :--- | :--- | :--- | :--- |
| **Dynamic Island** | `dynamic_island/main.py` | Top-center ARGB pill (clock, status, 4 tabs, notifications, audio slider) | `dynamic_island.sock` (`0600`) | Syncs with Status Pill & Dock; runs `WallpaperThemeWatcher`; queries monitors off-thread |
| **Status Pill** | `control_center/status_pill.py` | Top-right pill (Wi-Fi, BT, audio %, battery %, clock, CC glyph, power) | `status_pill.sock` (`0600`) | Syncs with Island & Dock; click toggles Control Center; scroll adjusts audio |
| **Liquid Glass Dock** | `dock/liquid_dock.py` | Bottom-center floating dock (`10px` gap, hover zoom, `autohide`) | `liquid_dock.sock` (`0600`) | Syncs with Island & Pill; reads `.desktop` launchers; uses `spawn_detached()` |
| **Control Center** | `control_center/main.py` | Top-right 2-column frosted Quick Settings dashboard (on-demand) | `control_center.sock` (`0600`) | Controls Wi-Fi, BT, Airplane, Volume, Brightness, Night Light, DND, Power; `180s` idle reap |
| **Task View** | `task_view/main.py` | Full-screen window & workspace overview (on-demand) | `task_view.sock` (`0600`) | Async `PreviewCache` captures via `import`; `Wnck` focus/move/close; `180s` idle reap |
| **Gesture Daemon** | `gestures/evdev_daemon.py` | Pure-Python 3-finger multitouch listener (zero GTK imports) | PID only (`gesture_daemon.pid`) | Reads `/dev/input/event5`; dispatches `gesture_manager.py` via daemon-reaped subprocess |
| **Shake Cursor** | `cursor_scaler/shake_cursor.py` | Click-through Cairo cursor scaler (`33Hz`, auto-hides offscreen) | PID only (`cursor_scaler.pid`) | Standalone pointer motion overlay |
| **Settings App** | `settings_app/main.py` | 9-tab dark GTK 3 configuration GUI | Client of IPC sockets | Edits `settings.json`, regenerates `picom.conf`, restarts Picom, reloads peers |
| **Optional Top Bar** | `top_bar/bar.py` | Translucent top menu bar (`enabled: false` by default) | `top_bar.sock` (`0600`) | Disabled to avoid conflict with Dynamic Island |

## 3. Shared Core Layer (`core/`)

- `core/__init__.py` — Canonical paths (`CONFIG_DIR`, `RUNTIME_DIR`, `BACKUP_DIR`, socket paths).
- `core/config_manager.py` — Deep merge, schema constraints/clamping, atomic save, corrupt-file recovery.
- `core/process_manager.py` — PID guards (`exclude_self=True`), `spawn_module()`, zombie-free `spawn_detached()`, `resolve_app_launcher_cmd()`, `send_ipc()`.
- `core/panel_sync.py` — Synchronized `sync_show` / `sync_hide` broadcasts across Dynamic Island, Status Pill, and Liquid Dock.
- `core/theme_manager.py` — Theme/icon fallback, `sync_gtk_settings_ini()` (keeps GTK 3.0 & 4.0 aligned with `xsettings`), `pre_apply_*.json` backup rotation.
- `core/wallpaper_palette.py` — Extracts tint/accent/rim colors from the active wallpaper and hot-reloads UI surfaces.
- `core/system_detector.py` — Hardware/OS/compositor detection (no `shell=True`).
- `core/autostart_manager.py` — Manages `~/.config/autostart/kalios-sonoma.desktop`.

## 4. Runtime Flow & Threading Model

- **Startup:** `xfce4-session` starts `picom` via `/etc/xdg/autostart/picom.desktop`, then runs `scripts/start.sh` via `~/.config/autostart/kalios-sonoma.desktop` (`X-GNOME-Autostart-Delay=2`). `start.sh` retires legacy `xfce4-panel` (`disable_xfce_panel: true`) and launches the 5 core Python daemons (`dynamic_island`, `liquid_dock`, `status_pill`, `cursor_scaler`, `evdev_daemon`).
- **On-Demand Overlays:** `task_view` and `control_center` launch only when invoked (`Super+Tab`, `Super+A`, gestures, Dock, Status Pill) and exit automatically after `180s` continuously hidden (`preload_overlays: false`).
- **UI Safety:** Slow CLI/D-Bus/image-capture work executes on worker threads; GTK widget mutations occur strictly on the main loop via `GLib.idle_add`.
- **Compositor Safety:** `blur-background = false` globally in Picom v13; `rules:` enable `dual_kawase` blur strictly on KaliOS glass window classes.

See also: [CONFIGURATION.md](CONFIGURATION.md), [BACKUP.md](BACKUP.md), [RESTORE.md](RESTORE.md), [DEVELOPMENT.md](DEVELOPMENT.md).
