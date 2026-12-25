# Phase 1 Closure — 09 Final Performance & Stability Benchmark

**Date:** 2026-12-25 +05:30

## Steady-State Core 6 Daemons (After Full 180s Overlay Reap)

| PID | Process | CPU % | RSS (KB) | RSS (MB) | Uptime |
| ---: | :--- | ---: | ---: | ---: | ---: |
| `1383` | `picom` | `3.1%` | `96,460` | `94.2 MB` | `35:59` |
| `20488` | `dynamic_island.main` | `2.3%` | `81,960` | `80.0 MB` | `03:20` |
| `19557` | `dock.liquid_dock` | `1.2%` | `76,540` | `74.7 MB` | `04:08` |
| `19558` | `control_center.status_pill` | `0.6%` | `74,904` | `73.1 MB` | `04:08` |
| `19559` | `cursor_scaler.shake_cursor` | `1.3%` | `66,236` | `64.7 MB` | `04:08` |
| `19560` | `gestures.evdev_daemon` | `0.2%` | `29,280` | `28.6 MB` | `04:08` |
| **Total** | **6 core daemons** | **`8.7%` sum** | **`425,380 KB`** | **`415.4 MB`** | — |

## On-Demand Overlays (Measured While Open vs Reaped)
- `task_view`: `82,324–83,200 KB` (`81.3 MB`) open → **`0 KB`** after `180s` hidden.
- `control_center`: `90,648–92,580 KB` (`90.4 MB`) open → **`0 KB`** after `180s` hidden.
- **Total verified idle RSS reclaimed:** **`175,780 KB` (`171.7 MB`)** during real 180s test.

## Comparison Across Milestones
| Milestone | Processes | KaliOS + Picom RSS | Notes |
| :--- | ---: | ---: | :--- |
| Earlier Phase 1 Baseline (hist.) | `8` | `581.3 MB` | Before idle reap |
| Closure Initial Audit (`19:01`) | `8` | `589.7 MB` | Both overlays open |
| Earlier Phase 1 Optimized (hist.) | `6` | `415.4 MB` | Core 6 only |
| **Closure Final Steady-State** | **`6`** | **`415.4 MB`** (`425,380 KB`) | **Consistent `-174.3 MB` vs closure start (`-29.6%`)** |

## Host System Snapshot (Includes Concurrent Desktop Apps)
- RAM: `7,634 MiB` total · `3,997 MiB` used · `3,636 MiB` available · `0 MiB` swap used.
- `vmstat 1 4`: samples 2–4 showed `38%–39%` idle (`61%–62%` busy) due to concurrent desktop/IDE activity during benchmark capture — per-process KaliOS CPU sum remained low (`8.7%` including `picom`).
- Zombie processes: **`0`**.
- Duplicate issues: **`0`**.
- Runtime errors: **`0`**.
