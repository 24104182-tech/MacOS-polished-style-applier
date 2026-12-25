# KaliOS Sonoma Edition — Before vs. After Performance Report

Measured live on **2026-12-24** on `Intel Core i3-1005G1` (4 threads, `7.5 GiB` RAM, Intel Iris Plus Graphics G1, Kali GNU/Linux Rolling `2026.4`, XFCE `4.20.8`, Picom `v13`).

## Summary Comparison (Measured Values)

| Metric | Before Optimization | After Optimization | Delta |
|---|---:|---:|---:|
| Active KaliOS background processes | `7` | `4` *(+1 light `evdev_daemon` after re-login)* | **`-3` resident procs** |
| Total KaliOS RAM (RSS) | `592.8 MB` | `356.3 MB` | **`-236.5 MB` (`-39.9%`)** |
| `dynamic_island` idle CPU | `1.7%` | `0.5%` | **`-70.6%`** |
| `liquid_dock` idle CPU | `1.9%` | `0.0%` | **`-100%` idle** |
| `cursor_scaler` CPU | `0.9%` | `1.5%` (instantaneous `top` sample) | Same lightweight range |
| `picom` blur scope | Global (`blur-background = true`, strength `8`) | **Scoped only to KaliOS glass UI** (`balanced` strength `4`) | Major GPU relief on i3 Ice Lake |
| `task_view` resident RAM | `89.8 MB` (always-on) | **`0 MB` idle** (on-demand launch) | **`-89.8 MB`** |
| `control_center` resident RAM | `65.1 MB` (always-on) | **`0 MB` idle** (on-demand launch) | **`-65.1 MB`** |
| `gesture_daemon` architecture | `82.8 MB` (imported GTK3/Wnck in listener) | `gestures/evdev_daemon.py` (pure stdlib + `evdev`, zero GTK) | Eliminates GTK bloat when active |
| Duplicate process issues | N/A | **`0` issues** (`scripts/process_audit.sh`) | Clean |
| Cold stack startup (`scripts/start.sh`) | — | **`3,630 ms`** | Verified live |
| On-demand spawn call (`task_view` / `control_center`) | — | `1 ms` / `3 ms` dispatch | Instant trigger |
| Dynamic Island clock redraws (`show_seconds=false`) | `60 / min` | **`1 / min`** (dirty-check on minute string) | **`-98.3%` idle redraws** |
| Dynamic Island CLI/D-Bus polling (collapsed) | Every `2.0 s` | Every `12.0 s` (`3.5 s` local proc/sysfs only) | **`~83%` fewer subprocess spawns** |
| Wallpaper watcher polling | Every `3.0 s` + `xrandr` | Every `12.0 s` + cached monitor name | **`~75%` fewer spawns** |

*(Note: `picom` instantaneous `%CPU` was `6.0%` during active IDE screen repaints in `top -b -n 2 -d 2`. Earlier `task_view` / `control_center` IPC roundtrip was `0.25 ms` / `0.22 ms` when preloaded; on-demand mode trades a brief first-open load for `-155 MB` permanent RAM savings. Set `system.preload_overlays = true` in Settings → System & Recovery if you prefer them always resident.)*

## Compositor Performance Profiles Added

Switch anytime in **KaliOS Settings → Effects & Picom** (`effects.profile`):

- **`performance`**: `blur = none`, shadows off, fading off, `corner-radius = 8`, `unredir-if-possible = true`
- **`balanced`** *(active default)*: `dual_kawase` strength `4` **only on KaliOS glass UI**, `shadow-radius = 12`, `corner-radius = 12`, `unredir-if-possible = true`
- **`premium`**: `dual_kawase` strength `7` **only on KaliOS glass UI**, `shadow-radius = 18`, `corner-radius = 14`

## Diagnostic & Recovery Scripts Created

- [full_diagnostics.sh](file:///home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/full_diagnostics.sh)
- [performance_monitor.sh](file:///home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/performance_monitor.sh)
- [process_audit.sh](file:///home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/process_audit.sh)
- [compositor_check.sh](file:///home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/compositor_check.sh)
- [gesture_check.sh](file:///home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/gesture_check.sh)
- [repair.sh](file:///home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/repair.sh)
