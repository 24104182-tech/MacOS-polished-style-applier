# KaliOS — Sonoma Edition · Module Structure (Post-Release Phase 2)

## Core Infrastructure (`core/`)
| Module | LOC | Responsibility |
| :--- | ---: | :--- |
| `core/__init__.py` | `37` | Project paths, runtime dir resolution, socket path constants |
| `core/config_manager.py` | `300` | Validated JSON config (`CONSTRAINTS` incl. `dock.use_liquid_dock` & `CRITICAL` log level), atomic writes, corrupt backup |
| `core/ipc.py` | `212` | **New** — `UnixIPCServer` (mode `0600`), `validate_ipc_message()`, `send_ipc_command()`, `RESTART_REQUIRED_KEYS`, `broadcast_settings_reload()` |
| `core/logging_config.py` | `40` | **New** — Centralized idempotent stderr logging formatter & level resolver |
| `core/panel_sync.py` | `49` | Synchronized panel reveal/hide IPC helper (backward-compatible) |
| `core/process_manager.py` | `209` | PID guards, `spawn_module()`, zombie-free `spawn_detached()`, `resolve_app_launcher_cmd()`, `send_ipc()` |
| `core/system_detector.py` | `392` | OS, desktop, GPU, Python module, and font detection |
| `core/theme_manager.py` | `334` | GTK/XFCE/icon/cursor theme application + `gtk-3.0`/`gtk-4.0` `settings.ini` sync |
| `core/wallpaper_palette.py` | `263` | Automatic wallpaper color palette extraction & live watcher |
| `core/autostart_manager.py` | `70` | `~/.config/autostart/kalios-sonoma.desktop` management |

## Dynamic Island (`dynamic_island/`)
| Module | LOC | Responsibility |
| :--- | ---: | :--- |
| `dynamic_island/main.py` | `141` | Entry point, `IPCServer(UnixIPCServer)` subclass, `configure_logging()` |
| `dynamic_island/ui.py` | `1,073` | `DynamicIslandWindow` — lifecycle, intellihide/trio sync, animations, polling, events, public IPC API |
| `dynamic_island/geometry.py` | `189` | **New** — `HitRegion`, monitor/pill/canvas sizing, X11 input shape & top strut helpers |
| `dynamic_island/renderer.py` | `647` | **New** — Cairo rendering for collapsed pill, notifications, expanded tabs, quick controls |
| `dynamic_island/actions.py` | `55` | **New** — Detached launcher, Wi-Fi radio toggle, MPRIS media action helpers |
| `dynamic_island/*_monitor.py`, `animations.py`, `notifications.py`, `widgets.py` | — | Unchanged telemetry, easing, toast queue, and Cairo widget primitives |

## Control Center & Status Pill (`control_center/`)
| Module | LOC | Responsibility |
| :--- | ---: | :--- |
| `control_center/main.py` | `842` | `ControlCenterWindow` (incl. `reload_config()`), `_CCIPC(UnixIPCServer)`, `configure_logging()` |
| `control_center/backends.py` | `150` | **New** — DND (`xfconf`), PipeWire sink list/set, local icon & strict `file://` album-art loader |
| `control_center/theme.py` | `44` | **New** — Dynamic accent CSS builder (`amber` vs `wallpaper`) & orb state helpers |
| `control_center/drawers.py` | `170` | **New** — Wi-Fi, Bluetooth, Audio Sink, and Notifications drawer renderers |
| `control_center/status_pill.py` | `661` | Top-right pill with dynamic clickable workspace dots, `reload_config()`, `_PillIPC(UnixIPCServer)` |

## Liquid Glass Dock (`dock/`)
| Module | LOC | Responsibility |
| :--- | ---: | :--- |
| `dock/liquid_dock.py` | `613` | `LiquidGlassDock` (incl. `reload_config()`), `_DockIPCServer(UnixIPCServer)`, `configure_logging()` |
| `dock/apps.py` | `206` | **New** — `DockItem`, `.desktop` parser, launcher discovery, icon pixbuf cache loader |
| `dock/renderer.py` | `139` | **New** — Cairo dock pill, hover wave zoom, launch bounce offset, running dots, tooltips |

## Other Daemons & Settings
- `task_view/main.py` (`138` LOC) — `_TaskViewIPC(UnixIPCServer)` with live `reload` + `configure_logging()`.
- `gestures/evdev_daemon.py` (`150` LOC) — Live `gestures.sock` (`UnixIPCServer`) reloading sensitivity, debounce, mappings, and enabled flag without restart.
- `cursor_scaler/shake_cursor.py` (`282` LOC) — `configure_logging()`.
- `settings_app/main.py` (`528` LOC) — Non-blocking background save/apply with `broadcast_settings_reload(force=True)` and restart-required change reporting.
- `settings_app/shortcuts_dialog.py` (`103` LOC) — Zero-warning standalone cheat-sheet dialog.
