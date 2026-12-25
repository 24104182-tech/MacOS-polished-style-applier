# Phase 1 — Known Issues & Bug Tracker

**Updated:** 2026-12-25 +05:30

| Bug ID | Description | Severity | Root Cause | Fix Applied | Test Performed | Status | Remaining Limitation |
| :--- | :--- | :---: | :--- | :--- | :--- | :---: | :--- |
| `BUG-P1-01` | `scripts/process_audit.sh` reported `picom: not running` while running, and omitted `status_pill` | Medium | Narrow pattern `picom --config` missed `/etc/xdg/autostart/picom.desktop`'s plain `picom` | Broadened to `(^|/)picom( |$)` + added `status_pill` | `bash scripts/process_audit.sh` → all 6 `[OK]`, `0` dupes | **FIXED AND TESTED** | None |
| `BUG-P1-02` | `~/.config/kalios-sonoma/settings.json` stored `"icon_theme_dark": "Adwaita"` while XFCE uses `WhiteSur-dark` | Medium | Config drifted after earlier theme resets | Synced to `"WhiteSur-dark"` (backed up first) | Config JSON verified | **FIXED AND TESTED** | Verify after next Settings Save & Apply |
| `BUG-P1-03` | On-demand overlays (`control_center`, `task_view`) stayed resident forever (`166 MB` idle RAM) | High | Daemons had no hidden idle exit timer when `preload_overlays=false` | Added `180s` hidden auto-reap (`system.overlay_idle_exit_s`) | Smoke-test launch/IPC/quit + RSS delta (`-165.9 MB`) | **FIXED AND TESTED** | Full `180s` wait not observed live yet |
| `BUG-P1-04` | `30` accumulated `pre_apply_*.json` backups in `~/.local/share/kalios-sonoma/backups/` | Low | `backup_xfce_appearance()` never pruned old snapshots | Keeps earliest baseline + latest 8 snapshots | `py_compile` + `unittest` | **FIXED AND TESTED** | Existing 30 files left intact until next apply |
| `BUG-P1-05` | Control Center ticked `_tick_clock()` every 1s even while hidden | Low | Missing `if not self.get_visible()` guard & minute dirty-check | Added visibility guard, minute key check, immediate refresh on `_show()` | Smoke test + IPC 3× cycle | **FIXED AND TESTED** | None |
| `BUG-P1-06` | Control Center showed `CPU 0%` briefly on very first open | Low | Delta read ran milliseconds after `__init__` prime | Enforce `>=0.18s` elapsed before first sample | `py_compile` + smoke test | **FIXED AND TESTED** | Visual re-check on cold open pending |
| `BUG-DI-01` | Rapid `collapse → 150ms → expand(tab)` kept previous tab briefly | Minor | `GLib.idle_add` queued behind `260ms` collapse animation | Deferred | 5× IPC stress test caught it | **NOT FIXED** | Rare under human click speed |
| `BUG-TV-02` | Task View `visible=False` at `+250ms` on cold `show` IPC | Minor | Synchronous `win.refresh()` preview capture before `show_all()` | Deferred | 3× IPC stress test caught it | **NOT FIXED** | Make preview refresh async in Phase 2 |
| `BUG-CFG-01` | Project repo `config/settings.json` has stale pre-redesign schema | Low | Older file kept alongside `config/default_config.json` | Documented (left untouched to avoid breaking refs) | File inspection | **NOT FIXED** | Sync or remove in Phase 2 |
| `BUG-GIT-01` | No Git repository initialized yet | Low | Project created directly in scratch dir | Documented | `git status` check | **NOT FIXED** | Recommend `git init` before Phase 2 |
| `BUG-DOC-01` | `README.md` & `ARCHITECTURE.md` predate `status_pill` / Ref 1 CC / `disable_xfce_panel` | Low | Rapid iteration | Documented | File inspection | **NOT FIXED** | Refresh docs before Phase 2 |
| `HW-PLANK-01` | `plank` binary is not installed | Info | Not installed on Kali host; `dock/liquid_dock.py` is the active dock | Documented honestly | `which plank` | **BLOCKED BY HARDWARE** *(pkg absent)* | `liquid_dock.py` replaces Plank cleanly |
| `TEST-BOOT-01` | Logout/reboot login-to-desktop readiness & multi-monitor not tested | Info | Cannot safely reboot session during automated run | Documented | — | **NOT TESTED** | Manual user check recommended |
| `TEST-VIS-01` | Browser scrolling / video playback tearing check not automated | Info | Subjective visual verification | Documented | — | **NOT TESTED** | Manual user check recommended |
| `ARCH-01` | Large UI files (`ui.py` `1,868`, `control_center/main.py` `1,069`, `liquid_dock.py` `938` LOC) | Low | Organic feature growth | Documented | `wc -l` audit | **NOT FIXED** | Refactor into submodules in Phase 2 |
