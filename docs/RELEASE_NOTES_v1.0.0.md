# KaliOS — Sonoma Edition · Release Notes (`v1.0.0-rc1`)

**Date:** 2026-12-25 +05:30 · **Status:** `CONDITIONALLY READY FOR v1.0.0`

## Highlights
- **6 Core Daemons Only:** Dynamic Island, Liquid Glass Dock, Top-Right Status Pill, Shake Cursor Overlay, pure-Python `evdev` Gesture Daemon, and Picom v13 compositor (`440.2 MB` idle total / `320.2 MB` Python subtotal — **`-24.3%`** vs initial baseline).
- **On-Demand Overlays:** Task View and Control Center auto-exit after `180s` hidden to reclaim ~`170 MB` RAM when unused.
- **Unified Secure IPC (`core/ipc.py`):** All 6 daemons support live settings reload (`8.1 ms`) over mode-`0600` local Unix sockets with strict JSON validation.
- **Touchpad Gestures & App Exposé:** Full 3- and 4-finger gesture support with child-process reaping (`0` zombies).
- **Theme Consistency:** WhiteSur Dark synced across GTK 3, GTK 4, `xsettings`, `qt5ct`, and `qt6ct`, with Amber / Follow Wallpaper accent toggle and strictly local MPRIS2 album art.
- **Clean Architecture:** Refactored oversized UI modules (`-37.1%` LOC), narrowed broad `except Exception` handlers (`79 → 8`, `-89.9%`), centralized structured logging (`core/logging_config.py`), and `32/32` passing automated tests.

## Known Limitations
See [KNOWN_ISSUES.md](KNOWN_ISSUES.md) and [FINAL_RELEASE_SIGNOFF.md](FINAL_RELEASE_SIGNOFF.md) for the 4 open P3 items and remaining manual hardware checks.
