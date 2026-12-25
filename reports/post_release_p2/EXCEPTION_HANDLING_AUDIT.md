# KaliOS — Sonoma Edition · Exception Handling Audit

## Summary
- **Pre-P2 baseline:** `79` actual `except Exception` handlers (`80` grep hits including 1 string literal).
- **Post-P2 current:** **`8` genuine safety-boundary handlers** (`9` grep hits including 1 string literal).
- **Reduction:** **`-71` broad handlers (`-89.9%`)**.

## Narrowed Categories
All non-boundary catches were replaced with concrete exception tuples and diagnostic logging (`logger.debug`/`logger.warning`):
- Optional GI / library imports (`Wnck`, `Gtk`, `GLib`, `evdev`, optional modules) → `(ImportError, ValueError)` or `ImportError`.
- Cairo & Gdk/Gtk input-shape/CSS/pixbuf calls → `(AttributeError, TypeError, cairo.Error)` / `(GLib.Error, OSError, ValueError)`.
- D-Bus / MPRIS2 calls → `(dbus.DBusException, OSError, KeyError, TypeError, ValueError)`.
- `psutil` / `/proc` / `/sys` telemetry → `(OSError, ValueError, RuntimeError, AttributeError)`.
- Subprocess / launcher calls → `(OSError, subprocess.SubprocessError)` / `(OSError, ValueError)`.
- IPC socket parsing & I/O → `(json.JSONDecodeError, ValueError, TypeError, OSError)`.
- Widget getter / config validation → `(TypeError, ValueError, AttributeError)`.

## All 8 Remaining Intentional `except Exception` Boundaries
| Location | Reason Retained | Logging |
| :--- | :--- | :--- |
| `core/config_manager.py:299` | Isolates arbitrary caller-registered config listener callbacks | `logger.exception` |
| `core/wallpaper_palette.py:246` | Prevents transient wallpaper watcher errors from killing daemon thread | `logger.warning`/`debug` |
| `dynamic_island/ui.py:687` | Top-level background telemetry poll loop safety boundary | `logger.warning` |
| `control_center/status_pill.py:380` | Top-level background status pill poll loop safety boundary | silent (consider `logger.debug` in future) |
| `top_bar/bar.py:160` | Legacy optional top-bar poll loop safety boundary | silent (inactive daemon) |
| `task_view/overview.py:183` | Isolates external `import` screenshot failures inside background worker | `logger.debug` |
| `gestures/gesture_manager.py:103` | Wnck show-desktop fallback boundary before `xdotool` fallback | `logger.debug` |
| `gestures/gesture_manager.py:143` | Wnck desktop-switch fallback boundary before `xdotool`/`wmctrl` | `logger.debug` |

*(Line `core/system_detector.py:111` is a quoted Python source string literal used in an inline probe snippet, not a runtime handler.)*
