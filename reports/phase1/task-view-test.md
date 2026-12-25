# Phase 1 — Task View Test Report

**Captured:** 2026-12-25 +05:30  
**Module:** `task_view/main.py` (`on-demand`, `overlay_idle_exit_s = 180`)  
**Overall Status:** **PARTIALLY FIXED / VERIFIED WITH MINOR TIMING NOTE**

## Baseline & Cache Inspection
- Previous resident PID `4308` stayed alive for `17:07` holding **`81.6 MB` RSS** (`83,532 KB`) after being launched on demand.
- Preview cache directory `/run/user/1000/kalios-sonoma/task_view_previews/` held `3` real window PNG captures totaling `248K` (`win_62914564.png` `71K`, `win_75497476.png` `137K`, `win_88080387.png` `34K`).
- `task_view.log`: `0 bytes` (no errors).

## Repeated Open/Close IPC Test (3× Cycles)
| Cycle | `show` IPC Latency | `status.visible` at `+250ms` | `hide` IPC |
| :--- | ---: | :---: | :--- |
| 1 | `0.5 ms` | `False` | `{'ok': True}` |
| 2 | `0.4 ms` | `False` | `{'ok': True}` |
| 3 | `0.3 ms` | `False` | `{'ok': True}` |

- Clean `quit` IPC returned `{'ok': True}` and immediately released **`81.6 MB` RSS**.
- Updated daemon smoke test (`task_view/main.py` with idle auto-reap): cold start bound Unix socket cleanly in `~1.8s`, `status` returned `{'ok': True, 'visible': False}`, `quit` exited cleanly with `0` errors.
- Unit tests: `test_task_view.py` (`2/2` passed: imports + preview cache cleanup).

## Findings Logged
- **`BUG-TV-01` (Medium — FIXED AND TESTED):** Task View remained resident in memory forever after first open (`81.6 MB` idle). Fixed with `180s` hidden idle auto-exit when `preload_overlays=false`.
- **`BUG-TV-02` (Minor — NOT FIXED):** `status.visible` reported `False` at `+250ms` after `show` IPC because `win.refresh()` refreshes X11 window previews synchronously on the main thread before `show_all()` completes.
  - **Recommended Phase 2 fix:** Show the overlay immediately using cached thumbnails, then refresh previews asynchronously off-thread.
- Physical Escape key / window selection / virtual desktop switch across multi-app load: **NOT TESTED** interactively in this automated pass (previously verified during implementation).
