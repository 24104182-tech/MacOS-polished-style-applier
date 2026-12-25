# KaliOS — Sonoma Edition · Performance Comparison (P2 vs P1)

## Steady-State Memory (6 Core Daemons, Overlays Idle)

| Component | Post-Release P1 (`66c52d5`) | Post-Release P2 (`84f1583`) | Delta |
| :--- | ---: | ---: | ---: |
| `picom` (`v13`, GLX + scoped `dual_kawase`) | `122,000 KB` (`119.1 MB`) | `122,676 KB` (`119.8 MB`) | `+0.7 MB` |
| `dynamic_island.main` | `82,288 KB` (`80.4 MB`) | `81,560 KB` (`79.6 MB`) | **`-0.8 MB`** |
| `dock.liquid_dock` | `75,164 KB` (`73.4 MB`) | `74,844 KB` (`73.1 MB`) | **`-0.3 MB`** |
| `control_center.status_pill` | `75,092 KB` (`73.3 MB`) | `74,628 KB` (`72.9 MB`) | **`-0.4 MB`** |
| `cursor_scaler.shake_cursor` | `65,656 KB` (`64.1 MB`) | `65,552 KB` (`64.0 MB`) | **`-0.1 MB`** |
| `gestures.evdev_daemon` *(now incl. `gestures.sock`)* | `29,228 KB` (`28.5 MB`) | `29,404 KB` (`28.7 MB`) | `+0.2 MB` |
| `control_center.main` *(on-demand overlay)* | `0 KB` | `0 KB` | `0.0 MB` *(180s idle reap)* |
| `task_view.main` *(on-demand overlay)* | `0 KB` | `0 KB` | `0.0 MB` *(180s idle reap)* |
| **Python 5-Daemon Subtotal** | `327,428 KB` (`319.8 MB`) | **`325,988 KB` (`318.3 MB`)** | **`-1.5 MB (-0.5%)`** |
| **Core 6 Total (incl. Picom)** | `449,428 KB` (`438.9 MB`) | **`448,664 KB` (`438.1 MB`)** | **`-0.8 MB (-0.2%)`** |

## Key Takeaways
- **Zero extra daemons added:** Still strictly `6` core daemons (`0` duplicates, `0` zombies).
- **Historical comparison vs initial Phase 1 baseline (`581.3 MB`, `8` procs):** **`-143.2 MB (-24.6%)`** total RSS reduction even with all P1 + P2 features added.
- **No memory regression:** Modularization, `core/ipc.py`, `core/logging_config.py`, and `gestures.sock` slightly **reduced** the Python 5-daemon footprint (`-1.5 MB`).
- **Compositor health:** `scripts/compositor_check.sh` reports `[OK] Compositor state healthy` (`xfwm4 use_compositing=false`, single `picom v13` GLX + VSync).
- **Network listeners:** `0` KaliOS TCP/UDP listeners (`ss -tulpn` confirms `PID 2808` is stock `/usr/bin/wsdd --no-h`).
