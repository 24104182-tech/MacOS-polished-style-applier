# KaliOS — Sonoma Edition · Known Issues & Limitations (Post-Release Phase 2)

## Resolved in Post-Release Phase 2
- **Oversized UI monoliths (`ARCH-01`):** Split `dynamic_island/ui.py` (`1,901 → 1,073`), `control_center/main.py` (`1,167 → 842`), and `dock/liquid_dock.py` (`949 → 613`).
- **Broad `except Exception` sprawl:** Reduced `79` actual handlers → `8` justified safety boundaries (`-89.9%`).
- **Missing daemon logging setup:** Centralized `core/logging_config.py` across all 9 entrypoints.
- **Duplicate socket servers & partial settings reload:** Unified onto `core/ipc.py` (`UnixIPCServer`) with `6/6` live reload including `gestures.sock`.
- **Config key drift:** Reconciled `dock.use_liquid_dock` and added `CRITICAL` log level (`135/135` identical keys).
- **Physical 4-finger swipe up:** Verified live in `gesture_daemon.log` (`4-finger swipe up -> task-view`).

## Remaining Low / Minor Items
1. **`dynamic_island/ui.py` (`1,073` LOC):** Already reduced `-43.6%`; optional future split of intellihide/Wnck controller into `dynamic_island/intellihide.py` if further reduction is desired.
2. **Silent poll-loop fallback:** `control_center/status_pill.py:380` and inactive `top_bar/bar.py:160` catch `Exception` without logging — low risk, easy `logger.debug` follow-up.
3. **Historical `NameError` entry in `dynamic_island.log`:** Harmless leftover line from the pre-fix P2 restart (fixed in `84f1583`; current process healthy with `0` new errors).
4. **Multi-monitor support:** Not implemented (only `eDP-1` connected; design roadmap documented in `ARCHITECTURE_REFACTOR_REPORT.md`).

## Unverified Manual Checks (`NOT TESTED`)
- Logout / reboot autostart check (`bash scripts/process_audit.sh` post-login).
- Suspend / resume behavior.
- External display hot-plug (`HDMI-1` / `DP-1..4` disconnected).
- Subjective browser scrolling / video playback tearing check.
- Physical 4-finger swipe **Down** (App Exposé) and **Left/Right** (workspaces) — swipe **Up** already observed live.
