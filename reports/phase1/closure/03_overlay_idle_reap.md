# Phase 1 Closure — 03 Real 180-Second Overlay Idle Reap Verification

**Date:** 2026-12-25 +05:30  
**Config Verified:** `system.preload_overlays = false`, `system.overlay_idle_exit_s = 180`  
**Test Duration:** `3m37s` (full unshortened 180+ second live countdown via `task-878`)

## Measured Timeline (Actual Logs)

| Time | Elapsed Hidden | `task_view` (`PID 19917`) | `control_center` (`PID 19918`) | Combined RSS |
| :--- | ---: | :--- | :--- | ---: |
| `19:02:50` | Open | `alive`, `visible=True`, `82,324 KB` | `alive`, `visible=True`, `90,648 KB` | `172,972 KB` (`168.9 MB`) |
| `19:02:51` | `0.0s` (hidden) | Hidden via IPC | Hidden via IPC | — |
| `19:03:21` | `30.0s` | `alive`, `83,200 KB` | `alive`, `92,580 KB` | `175,780 KB` (`171.7 MB`) |
| `19:03:51` | `60.0s` | `alive`, `83,200 KB` | `alive`, `92,580 KB` | `175,780 KB` (`171.7 MB`) |
| `19:04:21` | `90.0s` | `alive`, `83,200 KB` | `alive`, `92,580 KB` | `175,780 KB` (`171.7 MB`) |
| `19:04:51` | `120.0s` | `alive`, `83,200 KB` | `alive`, `92,580 KB` | `175,780 KB` (`171.7 MB`) |
| `19:05:21` | `150.0s` | `alive`, `83,200 KB` | `alive`, `92,580 KB` | `175,780 KB` (`171.7 MB`) |
| `19:05:51` | `180.0s` | `alive`, `83,200 KB` | `alive`, `92,580 KB` | `175,780 KB` (`171.7 MB`) |
| `19:06:06` | `195.0s` | `alive`, `83,200 KB` | `alive`, `92,580 KB` | `175,780 KB` (`171.7 MB`) |
| `19:06:21` | **`210.0s`** | **EXITED (`rss=0 KB`)** | **EXITED (`rss=0 KB`)** | **`0 KB` (`-171.7 MB`)** |
| `19:06:23` | Reopen test | `PID 22265`, ready `2,211ms` | `PID 22266`, ready `52ms` | Clean relaunch |

## Why Exit Fired Between `195s` and `210s`
- The reap loop polls every `15s` via `GLib.timeout_add_seconds(15, _idle_reap)`.
- First tick after hide records `hidden_since` (`T ≈ 15s`); `180s` later (`T ≈ 195s–210s`) both processes call `Gtk.main_quit()` cleanly.
- Verified after test script exited: `0` zombie processes, `0` duplicate instances, `task_view` and `control_center` both reported `[IDLE] not running` in `scripts/process_audit.sh`.

## Notes
- Re-opening before `180s` resets `hidden_since[0] = None` when `win.get_visible()` is `True`.
- `preload_overlays=true` skips registering `_idle_reap` entirely.
- **Final Status:** **PASS** (full real 180s+ countdown verified)
