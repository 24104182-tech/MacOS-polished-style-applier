# KaliOS — Sonoma Edition · Live Settings Synchronization Report

## Architecture (`core/ipc.py`)
No permanent sync daemon was added. All 6 components reuse `UnixIPCServer` (runtime dir mode `0700`, sockets mode `0600`) and respond to `{"action": "reload"}`:

| Component | Socket | Live-Applied Settings |
| :--- | :--- | :--- |
| **Dynamic Island** | `dynamic_island.sock` | Dimensions, margins, opacity, tint, border, animations, speed, notification duration, poll interval, intellihide, strut |
| **Liquid Glass Dock** | `liquid_dock.sock` | `icon_size`, `zoom_enabled`, `zoom_percent`, `hide_mode`, animations/speed, tint/rim |
| **Status Pill** | `status_pill.sock` | `pill_top_margin`, `right_margin`, `pill_intellihide`, accent/tint |
| **Control Center** | `control_center.sock` | `accent_mode` (`amber` / `wallpaper`), `appearance.accent_color`, position & margins |
| **Task View** | `task_view.sock` | `card_width`, `grid_spacing`, `animation_speed`, `preview_refresh_s`, `show_desktops` |
| **Gesture Daemon** | `gestures.sock` *(new)* | `enabled`, `sensitivity` (`threshold_ratio`), `debounce_ms`, swipe mappings |

## Restart-Required Settings (Explicitly Flagged)
`detect_restart_required_changes()` compares pre/post save snapshots and reports in the Settings status bar:
- `effects.profile`, `effects.backend`, `effects.compositor` (restarts Picom automatically when changed)
- `dock.use_liquid_dock`
- `system.start_picom`, `system.preload_overlays`, `system.start_plank`
- `gestures.backend`

## Safety & Validation Guarantees
- **Input validation:** `validate_ipc_message()` rejects empty payloads, malformed JSON, non-object JSON, and missing/non-string `action`.
- **Debouncing:** `broadcast_settings_reload()` ignores duplicate broadcasts within `250ms` unless `force=True`.
- **Non-blocking UI:** `settings_app/main.py` runs save/apply & reload broadcast on a background thread and updates status via `GLib.idle_add`.
- **Idle-safe:** Unopened on-demand overlays (`control_center`, `task_view`) report `status: "idle"` instead of erroring or auto-spawning.

## Verified Live Test Results
```text
BROADCAST_RELOAD_ALL_6:
  dynamic_island: {'ok': True, 'status': 'reloaded'}
  liquid_dock:    {'ok': True, 'status': 'reloaded'}
  status_pill:    {'ok': True, 'status': 'reloaded'}
  control_center: {'ok': True, 'status': 'reloaded'}
  task_view:      {'ok': True, 'status': 'reloaded'}
  evdev_daemon:   {'ok': True, 'status': 'reloaded'}

DI_MALFORMED: {"ok": false, "error": "malformed JSON: Expecting property name enclosed in double quotes"}
```
Active sockets verified `srw-------` (`0600`): `dynamic_island.sock`, `gestures.sock`, `liquid_dock.sock`, `status_pill.sock`.
