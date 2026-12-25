# KaliOS — Sonoma Edition · Updated Changelog

## Post-Release Phase 2 (`feat/post-release-p2`, 2026-12-25)
- **Dynamic Island Refactor (`ba0e839`):** Extracted `dynamic_island/geometry.py`, `dynamic_island/renderer.py`, and `dynamic_island/actions.py`; `ui.py` reduced `1,901 → 1,073 LOC` (`-43.6%`).
- **Control Center Refactor (`a3e7471`):** Extracted `control_center/backends.py`, `control_center/theme.py`, and `control_center/drawers.py`; `main.py` reduced `1,167 → 842 LOC` (`-27.8%`).
- **Liquid Glass Dock Refactor (`93bbaff`):** Extracted `dock/apps.py` and `dock/renderer.py`; `liquid_dock.py` reduced `949 → 613 LOC` (`-35.4%`).
- **Exception Handling Cleanup (`5a900a8`):** Narrowed `79` actual `except Exception` handlers down to `8` documented process/worker safety boundaries (`-89.9%`).
- **Structured Logging & Config Sync (`975af75`):** Added `core/logging_config.py` across all daemons & settings UI; added `CRITICAL` log level and reconciled `dock.use_liquid_dock` (`135/135` identical keys).
- **Unified IPC & Live Settings Sync (`b615205`):** Added `core/ipc.py` (`UnixIPCServer`, `validate_ipc_message`, debounced `broadcast_settings_reload`, `detect_restart_required_changes`); added `gestures.sock` to `evdev_daemon.py`; updated `settings_app/main.py` for non-blocking background save/apply and explicit restart-required flags.
- **Hotfix & P2 Tests (`84f1583`):** Restored `RUNTIME_DIR` import in `dynamic_island/main.py` caught during live restart testing; added `tests/test_post_release_p2.py` (`32/32` passing, `0` warnings).
- **Reports:** Generated all 9 P2 reports in `reports/post_release_p2/` (score **`95/100`**, `CONDITIONALLY READY`).

## Post-Release Phase 1 (`feat/post-release-p1`, `66c52d5`, 2026-12-25)
- Added Qt5/Qt6 `WhiteSur-dark` sync (`BUG-P4-05`), trimmed `workspace_names` to 4 (`BUG-P4-06`), clickable workspace dots in Status Pill, 4-finger gestures, Task View App Exposé mode, Dock launch bounce animation, `ShortcutsCheatSheet` dialog (`0` `PyGIWarning`), Control Center accent mode toggle (`amber`/`wallpaper`), strictly local `file://` MPRIS album art, and `reports/POST_RELEASE_FINAL_REPORT.md` (`90/100`).

## Closure Phases 1–5 (`main`, up to `b50696f`, 2026-12-25)
- `b50696f`: Phase 5 documentation (`10/10` docs) & verified `scripts/backup.sh` archive.
- `0453d7a`: Phase 4 QA & fixes (`BUG-P4-01..04`: GTK 3/4 `settings.ini`, `spawn_detached()`, `xfce4-appfinder` fallback, cleared 4 colliding shortcuts).
- `d0c06ee`: Phase 2 gap audit + `BUG-P2-ZOMBIE-01` (`evdev_daemon` child reaping).
- `cc1603c`: Phase 1 Closure baseline (`BUG-TV-02`, `BUG-DI-01`, verified `180s` overlay idle reap reclaiming `171.7 MB`, config reconciliation, Git init).
