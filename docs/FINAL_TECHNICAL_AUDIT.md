# KaliOS — Sonoma Edition · Independent Technical Audit

- **Architecture:** Clean modular desktop overlay layer on Kali Linux XFCE `4.20.8` (X11), strictly preserving stock Kali packages and window manager. Six permanent core daemons (`picom`, `dynamic_island`, `liquid_dock`, `status_pill`, `cursor_scaler`, `evdev_daemon`) plus two on-demand overlays (`task_view`, `control_center`) that reap after `180s` hidden.
- **Code Organization:** Total `14,117` Python LOC. The 3 former monoliths were split (`dynamic_island/ui.py` `1,901→1,073`, `control_center/main.py` `1,167→842`, `dock/liquid_dock.py` `949→613` — `-37.1%`). Remaining minor debt: `ui.py` (`1,073` LOC) could optionally extract Wnck intellihide later (`BUG-UAT-03`).
- **IPC Design:** Unified `core/ipc.py` (`UnixIPCServer`, dir `0700`, socket `0600`, JSON schema validation, debounced reload broadcast, restart-required key detection). `6/6` daemons reload live in `8.1 ms`.
- **Error Handling & Logging:** Actual `except Exception` handlers reduced `79 → 8` (`-89.9%`). Centralized `core/logging_config.py` covers all 9 entrypoints with zero duplicate handlers and secret filtering in `kalios-doctor`.
- **Config & Updates:** Root `VERSION` (`1.0.0-rc1`), `core/version.py` SemVer gate, `core/migrations.py` (`v0→v1` with `0600` backup & atomic writes), and transactional `update.sh` (zero `sudo`, zero `apt upgrade`).
- **Honest Gaps:** No Git remote for automated GitHub Actions CI; RC1 tarball predates Phase 5 (must rebuild for `v1.0.0`); multi-monitor support is design-only (single `eDP-1` connected).
