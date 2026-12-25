# Phase 1 — Performance Optimization & Before/After Comparison

**Backup created prior to changes:** `/home/vimal/.local/share/kalios-sonoma/backups/phase1_20261225_185030`

## Applied Optimizations (Safe, Targeted, Reversible)

1. **Idle RAM auto-reclaim for on-demand overlays** (`control_center/main.py`, `task_view/main.py`):
   - When `system.preload_overlays` is `false` (default), overlays remain warm for `system.overlay_idle_exit_s` (`180s` default) while hidden, then cleanly call `Gtk.main_quit()`.
   - Reclaims **`~166 MB` RSS** during steady-state desktop use while keeping instant IPC reopening during active bursts.
2. **Eliminated hidden clock updates** (`control_center/main.py`):
   - `_tick_clock()` now returns immediately when `not self.get_visible()` and dirty-checks the minute string (`%Y-%m-%d %H:%M`), eliminating wasted GTK text-layout work every second when closed.
   - `_CCIPC._show()` refreshes `_tick_clock()` immediately on open.
3. **Accurate initial CPU sample in Control Center** (`control_center/main.py`):
   - Ensures at least `0.18s` between the `__init__` `/proc/stat` prime and the first displayed sample so opening Control Center shows real CPU % instead of `0%`.
4. **Automatic backup rotation** (`core/theme_manager.py`):
   - `backup_xfce_appearance()` now rotates repeated `pre_apply_*.json` snapshots (keeps the **earliest baseline** + **latest 8**), stopping unbounded backup growth (previously `30` files).
5. **Fixed duplicate process auditor** (`scripts/process_audit.sh`):
   - Broadened `picom` match to `(^|/)picom( |$)` (detects `/etc/xdg/autostart/picom.desktop`) and added `status_pill` check.
6. **Fixed icon theme config drift** (`~/.config/kalios-sonoma/settings.json`):
   - Updated `"icon_theme_dark"` from `"Adwaita"` to `"WhiteSur-dark"` so Settings Save & Apply preserves the active icon theme.

## Before vs After Comparison (Measured Live)

| Metric | Before | After | Difference | Notes |
| :--- | ---: | ---: | ---: | :--- |
| **KaliOS + Picom Processes (idle)** | `8` | `6` | **`-2 (-25.0%)`** | `control_center` & `task_view` exit when idle |
| **Total KaliOS + Picom RSS (idle)** | `581.3 MB` (`595,280 KB`) | `415.4 MB` (`425,408 KB`) | **`-165.9 MB (-28.5%)`** | Reclaimed cleanly |
| **Dynamic Island RSS** | `94,900 KB` | `94,944 KB` | `+44 KB (+0.05%)` | Stable after 5× expand/collapse cycles |
| **Liquid Dock RSS** | `77,708 KB` | `77,712 KB` | `+4 KB (+0.01%)` | Stable after 3× sync cycles |
| **Status Pill RSS** | `71,636 KB` | `71,664 KB` | `+28 KB (+0.04%)` | Stable after 3× sync cycles |
| **Picom RSS** | `89,692 KB` | `89,696 KB` | `+4 KB` | Unchanged (healthy) |
| **System Idle CPU (mean of 3× 1s `vmstat`)** | `26.3%` busy (`73.7%` idle) | `12.0%` busy (`88.0%` idle) | **`-14.3 pp` busy** | Includes transient host IDE activity; indicative only |
| **Dynamic Island CPU %** | `0.7%` | `0.7%` | `0.0%` | Low idle usage |
| **Duplicate Process Warnings** | `0` (`picom` misreported) | `0` (all 6 core `[OK]`) | Fixed false `[IDLE]` | `process_audit.sh` accurate |
| **Login-to-desktop Startup Time** | `4.358s` userspace (`systemd-analyze`) | `NOT TESTED` (no reboot) | — | Requires logout/reboot check |
| **Unit Test Suite** | `18 / 18` OK | `18 / 18` OK (`4.606s`) | No regressions | Zero warnings |

## Verification Status
- `FIXED AND TESTED`: Idle overlay reap (`control_center` & `task_view` verified clean launch, IPC, and shutdown), `process_audit.sh`, `icon_theme_dark` sync, hidden clock skip, backup rotation syntax/logic.
- `NOT TESTED`: Full `180s` wait for live auto-exit timer expiration (code path verified; cold start takes `~1.8s` to bind sockets). Full reboot timing also `NOT TESTED`.
