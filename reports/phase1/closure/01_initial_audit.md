# Phase 1 Closure — 01 Initial Audit & Baseline

**Captured:** 2026-12-25T19:01:12+05:30  
**Project Root:** `/home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma`  
**Git Status:** Not a Git repository (`fatal: not a git repository`)  
**Existing Phase 1 Backup:** `/home/vimal/.local/share/kalios-sonoma/backups/phase1_20261225_185030`

## Baseline Measurements (Current Run — Not Historical)

| Metric | Measured Value |
| :--- | :--- |
| Total RAM | `7,634 MiB` (`7.5 GiB`) |
| System RAM Used / Free / Available | `4,087 MiB` / `1,020 MiB` / `3,547 MiB` (`0 MiB` swap used) |
| Idle CPU (`vmstat 1 4`, samples 2–4 mean) | `16.7%` busy / `81.7%` idle (`us=12.7%`, `sy=5.3%`, `wa=0.3%`) |
| KaliOS + Picom Process Count | `8` (`6` core + `control_center` + `task_view` open from active session) |
| Picom Status | Running (`PID 1383`, parent `xfce4-session` `1140`, `89,692 KB` RSS, `2.8%` CPU) |
| XFWM4 Compositing | `false` (no conflict) |
| Zombie Processes Observed | `1` (`PID 18744 python3 <defunct>`) — noted for inspection |
| Startup Entry | `~/.config/autostart/kalios-sonoma.desktop` + `/etc/xdg/autostart/picom.desktop` |
| Duplicate Issues (`scripts/process_audit.sh`) | `0` (all 8 running reported `[OK]`, `plank` `[IDLE]`) |
| Baseline Unit Tests | `18 / 18` passed (`3.955s`) |
| Runtime Log Errors | `0` (`cursor_scaler`, `liquid_dock`, `status_pill`, `task_view` are `0` bytes; `dynamic_island.log` `162 B` info; `gesture_daemon.log` `1.3 KB` swipe events) |

## Per-Process Baseline RSS

| PID | Process | CPU % | RSS (KB) | RSS (MB) | Uptime |
| ---: | :--- | ---: | ---: | ---: | ---: |
| `1933` | `dynamic_island.main` | `0.6%` | `95,092` | `92.9 MB` | `30:35` |
| `17429` | `control_center.main --show` | `0.5%` | `94,748` | `92.5 MB` | `02:43` |
| `1383` | `picom` | `2.8%` | `89,692` | `87.6 MB` | `30:39` |
| `17868` | `task_view.main --show` | `0.6%` | `83,416` | `81.5 MB` | `02:21` |
| `1944` | `dock.liquid_dock` | `0.8%` | `77,656` | `75.8 MB` | `30:34` |
| `1945` | `control_center.status_pill` | `0.3%` | `71,808` | `70.1 MB` | `30:34` |
| `1946` | `cursor_scaler.shake_cursor` | `1.1%` | `62,096` | `60.6 MB` | `30:34` |
| `1951` | `gestures.evdev_daemon` | `0.3%` | `29,296` | `28.6 MB` | `30:34` |
| **Total** | **8 processes** | **`7.0%` sum** | **`603,804 KB`** | **`589.7 MB`** | — |

## Historical Comparison (Prior Phase 1 Report)
- Prior Phase 1 initial baseline (8 processes): `581.3 MB` (`595,280 KB`).
- Prior Phase 1 core 6-daemon optimized RSS: `415.4 MB` (`425,408 KB`).
- Current core 6-daemon subtotal: `425,640 KB` (`415.7 MB`) — virtually identical.

## Config References Found
- `core/__init__.py`: defines `PROJECT_SETTINGS_PATH = config/settings.json` and `USER_SETTINGS_PATH = ~/.config/kalios-sonoma/settings.json`.
- Authoritative user config at runtime: `~/.config/kalios-sonoma/settings.json` (merged over `config/default_config.json`).
- `config/settings.json` is not referenced by application runtime code outside `core/__init__.py`.
- Backups directory contains `30` legacy `pre_apply_*.json` snapshots plus `phase1_20261225_185030` and `panel1_clear_20261224_193049`.
