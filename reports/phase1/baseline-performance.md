# Phase 1 — Baseline Performance Measurements

**Captured:** 2026-12-25 18:49:35 +05:30  
**Host:** `kali` · Linux `7.2.15+kali-amd64` · Kali GNU/Linux Rolling `2026.4`  
**Method:** Live non-synthetic measurements via `vmstat 1 4`, `ps`, `free -h`, `systemd-analyze`, `df -h`, `lsblk`, `glxinfo -B`, and Unix IPC latency probes.

## System Load & Boot Baseline

| Metric | Measured Value |
| :--- | :--- |
| Uptime / Load Average | `up 19 min`, load `1.50, 1.30, 0.99` |
| Total Running Processes | `272` |
| Firmware / Loader / Kernel / Userspace Boot | `2.711s + 5.758s + 8.154s + 4.358s = 20.982s` (`graphical.target` at `4.358s`) |
| Login-to-desktop readiness (manual) | `NOT TESTED` (requires logout/reboot measurement) |
| Total RAM / Used / Available / Swap | `7.5 GiB` / `3.8 GiB` / `3.7 GiB` / `0B` swap used (`7.7 GiB` total) |
| Disk (`/`) | `nvme0n1p2` (`SK hynix BC511 238.5G NVMe`) · `37G` used / `178G` avail (`17%`) |
| Thermal Zones | `acpitz`: `50.0°C` · `B0D4`: `65.0°C` · `x86_pkg_temp`: `65.0°C` |
| GPU Utilization | `NOT TESTED` (`intel_gpu_top` not invoked; GLX direct rendering confirmed) |

## CPU Baseline (`vmstat 1 4`, host desktop active with IDE)

| Sample | `us%` | `sy%` | `id%` | `wa%` | Busy% |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 1 (boot avg) | 13 | 4 | 83 | 1 | 17 |
| 2 | 26 | 7 | 67 | 1 | 33 |
| 3 | 11 | 4 | 84 | 1 | 16 |
| 4 | 23 | 6 | 70 | 1 | 30 |
| **Mean (samples 2–4)** | **20.0%** | **5.7%** | **73.7%** | **1.0%** | **26.3%** |

## KaliOS Process Baseline (8 Resident Processes)

| PID | Process | CPU % | RSS (KB) | RSS (MB) | Uptime |
| ---: | :--- | ---: | ---: | ---: | ---: |
| `1933` | `dynamic_island.main` | `0.7%` | `94,900` | `92.7 MB` | `18:55` |
| `1383` | `picom` | `2.7%` | `89,692` | `87.6 MB` | `19:00` |
| `2188` | `control_center.main --show` | `0.3%` | `86,424` | `84.4 MB` | `18:46` |
| `4308` | `task_view.main --show` | `0.1%` | `83,532` | `81.6 MB` | `17:07` |
| `1944` | `dock.liquid_dock` | `1.0%` | `77,708` | `75.9 MB` | `18:55` |
| `1945` | `control_center.status_pill` | `0.3%` | `71,636` | `70.0 MB` | `18:55` |
| `1946` | `cursor_scaler.shake_cursor` | `1.2%` | `62,092` | `60.6 MB` | `18:55` |
| `1951` | `gestures.evdev_daemon` | `0.3%` | `29,296` | `28.6 MB` | `18:55` |
| **Total** | **8 processes** | **`6.6%` sum** | **`595,280 KB`** | **`581.3 MB`** | — |

## IPC Baseline Round-Trip Latency

| Daemon | Latency | Response |
| :--- | ---: | :--- |
| `dynamic_island` | `0.6 ms` | `{'ok': True, 'expanded': False, ...}` |
| `task_view` | `0.5 ms` | `{'ok': True, 'visible': False}` |
| `control_center` | `0.3 ms` | `{'ok': True, 'visible': False}` |

## Key Bottlenecks Identified
1. **On-demand overlays stayed resident indefinitely:** `control_center` (`84.4 MB`) + `task_view` (`81.6 MB`) held **`166.0 MB`** idle RAM despite `system.preload_overlays = false`.
2. **`process_audit.sh` missed `picom` and `status_pill`:** Narrow `picom --config` pattern missed `/etc/xdg/autostart/picom.desktop`'s plain `picom` process.
3. **Config drift:** `~/.config/kalios-sonoma/settings.json` stored `"icon_theme_dark": "Adwaita"` instead of live `"WhiteSur-dark"`.
4. **Backup bloat:** `30` unrotated `pre_apply_*.json` files in `~/.local/share/kalios-sonoma/backups/`.
5. **Control Center idle clock ticks:** `_tick_clock()` ran every `1000ms` even while Control Center was hidden.
