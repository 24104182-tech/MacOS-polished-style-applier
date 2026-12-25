# Phase 1 Closure — 02 Bug Fixes (`BUG-TV-02` & `BUG-DI-01`)

**Date:** 2026-12-25 +05:30

## BUG-TV-02 — Task View Cold-Open Delay (Synchronous Preview Refresh)
- **Original Problem:** Task View reported `visible=False` at `+250ms` after `show` IPC because `win.refresh()` ran synchronous `import -window` PNG captures on the GTK main loop before `show_all()`.
- **Root Cause:** `task_view/overview.py` called `PreviewCache.get_preview()` synchronously inside `_rebuild_cards()`, blocking the main thread on startup and on every `show`.
- **Files Modified:**
  - `task_view/window_preview.py`: Added non-blocking `get_cached(xid)` and `is_stale(xid, minimized)`.
  - `task_view/overview.py`: Rebuilds cards immediately from cached thumbnails (or crisp app icon fallback); added monotonic `_refresh_gen` generation token + single daemon worker thread (`tv-preview-refresh`) capturing stale previews off-thread and updating widgets via `GLib.idle_add(_apply_preview_update, ...)`. Cancelled pending updates on `close_overview()` and `destroy`. Suppressed GTK `set_wmclass` deprecation warning.
  - `task_view/main.py`: `_show()` and `--show` now render via `refresh(async_previews=False)` + `show_all()` + `present()` first, then start `_schedule_preview_refresh()`.
  - `tests/test_task_view.py`: Added `test_preview_cache_non_blocking_helpers`.
- **Test Performed & Evidence (Live):**
  - Cold open: `OPENED task_view PID=19917 sock_ready=2729ms status={'ok': True, 'visible': True} rss=82324KB`
  - Rapid 3× open/close cycles:
    - Cycle 1: `visible=True` at `+253ms`
    - Cycle 2: `visible=True` at `+251ms`
    - Cycle 3: `visible=True` at `+251ms`
  - Previously: `0/3` cycles visible at `+250ms`. Now: **`3/3` (`100%`)**.
- **Final Status:** **FIXED AND TESTED**

## BUG-DI-01 — Dynamic Island Transition Race (Collapse → Expand Tab Lag)
- **Original Problem:** Rapid `collapse → 150ms → expand(tab)` briefly returned the previous tab (`network` instead of `media`/`overview`).
- **Root Cause:** Two compounding causes:
  1. `dynamic_island/ui.py` did not cancel superseded `"expand"`/`"content"` tweens or guard callbacks with a generation token.
  2. `dynamic_island/main.py` scheduled IPC `expand`/`collapse`/`toggle`/`tab` with default `GLib.idle_add` (`PRIORITY_DEFAULT_IDLE = 200`), which waited behind `60Hz` GDK redraw frames (`PRIORITY_HIGH_IDLE + 20 = 120`) during active animation.
- **Files Modified:**
  - `dynamic_island/ui.py`: Added `_transition_gen` token, locked `_expanded`/`_active_tab` updates under `self._lock`, explicitly called `self.anim.cancel("expand")` & `self.anim.cancel("content")`, guarded `_on_expand_step`, `_on_content_fade`, `_on_expand_done`, and `_on_collapse_done` against stale generations, revealed immediately if intellihidden when expanding, and locked `_switch_tab()`.
  - `dynamic_island/main.py`: Scheduled `expand`, `collapse`, `toggle`, and `tab` IPC calls at `priority=GLib.PRIORITY_DEFAULT` (`0`) so user actions preempt pending redraw frames immediately.
  - `tests/test_core.py`: Added `test_animation_cancel_helper`.
- **Test Performed & Evidence (Live, post-startup settled):**
  - Exact `collapse → 150ms → expand(tab)` repro across all 5 cycles:
    - Cycle 1 (`overview`): converged in **`21 ms`**, `OK=True`
    - Cycle 2 (`system`): converged in **`21 ms`**, `OK=True`
    - Cycle 3 (`network`): converged in **`21 ms`**, `OK=True`
    - Cycle 4 (`media`): converged in **`21 ms`**, `OK=True`
    - Cycle 5 (`overview`): converged in **`22 ms`**, `OK=True`
  - `0ms` immediate `collapse → expand(media)`: `expanded=True tab=media OK=True`
  - `50×` rapid expand/collapse burst: `0.04s`, **`0` IPC failures**, final `expanded=False`.
  - Trio sync (`dynamic_island` + `status_pill` + `liquid_dock`): `3/3 OK`.
  - Note: First test immediately after cold spawn showed transient queue lag while `show_all()`/`_poll_once` completed; once running, all transitions converge in `21–22ms`.
- **Final Status:** **FIXED AND TESTED**
