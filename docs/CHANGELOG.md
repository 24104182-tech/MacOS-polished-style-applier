# Changelog

All notable changes are recorded from verified Git history and session logs.

## Closure Phase 5 — Technical Documentation & Recovery System (2026-12-25)
- Added verified timestamped backup script (`scripts/backup.sh`) with SHA-256 checksum & `tar -tzf` integrity verification; tested safe extraction & byte-for-byte restore into `/tmp`.
- Published/synced complete 10-document suite in `docs/` (`README.md`, `ARCHITECTURE.md`, `INSTALLATION.md`, `CONFIGURATION.md`, `BACKUP.md`, `RESTORE.md`, `TROUBLESHOOTING.md`, `DEVELOPMENT.md`, `CHANGELOG.md`, `KNOWN_ISSUES.md`).

## Closure Phase 4 — Regression Testing & QA (`0453d7a`, 2026-12-25)
- **`BUG-P4-01` (HIGH):** Added `sync_gtk_settings_ini()` in `core/theme_manager.py`, synced `~/.config/gtk-3.0/settings.ini` and `~/.config/gtk-4.0/settings.ini` to `WhiteSur-Dark-blue`, `WhiteSur-dark`, `WhiteSur-cursors`, `Inter 10`.
- **`BUG-P4-02` (MEDIUM):** Added zombie-free `spawn_detached()` in `core/process_manager.py` and adopted it across `liquid_dock.py`, `dynamic_island/ui.py`, `control_center/main.py`, `control_center/status_pill.py`, and `settings_app/main.py`.
- **`BUG-P4-03` (MEDIUM):** Added `resolve_app_launcher_cmd()` falling back to `/usr/bin/xfce4-appfinder` when `xfce4-panel` is retired.
- **`BUG-P4-04` (MEDIUM):** Cleared 4 colliding `/xfwm4/custom` keyboard shortcut bindings (`<Super>Tab`, `<Super>d`, `<Primary><Alt>Left`, `<Primary><Alt>Right`).
- Added `test_spawn_detached_and_launcher_fallback` (`22/22` tests passing).
- Verified `0` KaliOS TCP/UDP listeners, `0` SUID files, `0` zombies, `413.7 MB` settled core RSS.

## Phase 2 Closure Gap Audit (`d0c06ee`, 2026-12-25)
- Honestly recorded `PHASE 2 NOT CLOSED` (no Phase 2 features developed yet).
- **`BUG-P2-ZOMBIE-01` (MEDIUM):** Fixed zombie child leak in `gestures/evdev_daemon.py` via daemon `proc.wait()` reaper thread.

## Phase 1 Closure Baseline (`cc1603c`, 2026-12-25)
- **`BUG-TV-02`:** Made Task View window preview refresh asynchronous (`get_cached()`, `is_stale()`, `_refresh_gen` worker). Verified `3/3` opens `visible=True` at `+251–253ms`.
- **`BUG-DI-01`:** Added `_transition_gen` cancellation/locking in `dynamic_island/ui.py` and elevated IPC priority to `GLib.PRIORITY_DEFAULT`. Verified `5/5` `150ms` repro cycles converged in `21–22ms`.
- Verified full unshortened `180s` overlay idle reap (`task_view` + `control_center` exited cleanly between `195s–210s`, reclaiming `171.7 MB` RSS).
- Reconciled `config/default_config.json`, `config/settings.json`, and `core/config_manager.py` (`overlay_idle_exit_s: 180`).
- Initialized Git repository (`main`) with clean `.gitignore` and secret scan.
- Fixed `scripts/process_audit.sh` (`picom` & `status_pill`), icon theme config drift, hidden clock skipping, and `pre_apply_*.json` backup rotation.

## Earlier Milestones (Pre-Git, 2026-12-24)
- Built core KaliOS-Sonoma suite, Liquid Glass Dock, Top-Right Status Pill, Ref 1 frosted Control Center, Picom v13 scoped `dual_kawase` blur + 3 working performance profiles, wallpaper-adaptive palette watcher, Shake Cursor overlay, pure-Python `evdev` 3-finger swipe daemon, Task View, and 9-tab Settings GUI.
- Retired legacy `xfce4-panel` cleanly (backup preserved) and synchronized reveal/hide across Dynamic Island, Status Pill, and Liquid Dock.
- Fixed `Antigravity IDE` `Path=` launcher resolution, off-screen tucked dock trigger coordinates, and async coalesced PipeWire volume slider.


## v1.0.0-rc1 — Post-Release Phases 1–4 (2026-12-25)
- **P1 (`66c52d5`):** Qt5/Qt6 `WhiteSur-dark`, 4 workspace names, Status Pill workspace dots, 4-finger gestures, App Exposé, Dock launch bounce, `ShortcutsCheatSheet`, Control Center accent toggle, local MPRIS2 album art.
- **P2 (`f3b8fcc`):** Modularized top 3 UI files (`-37.1%` LOC), narrowed `except Exception` `79 → 8`, added `core/logging_config.py`, unified `core/ipc.py` (`6/6` live reload in `8.1 ms`), reconciled `135/135` config keys, `32/32` tests.
- **P3/P4 RC1 (`release/v1.0.0-rc1`):** Verified backup, multi-state RSS benchmark (`440.2 MB` Core 6 / `320.2 MB` Python 5), recovery & security audit, built & `/tmp` sandbox-tested `releases/v1.0.0/kalios-sonoma-v1.0.0-rc1.tar.gz`, generated full UAT/UX/sign-off docs (**`95/100`**, **`CONDITIONALLY READY FOR v1.0.0`**).
