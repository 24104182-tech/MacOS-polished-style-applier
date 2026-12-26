# KaliOS — Sonoma Edition · Final Performance Evaluation

**Hardware:** Intel Core i3-1005G1 · `7.5 GiB` RAM · `1366×768` `eDP-1` · Intel Iris Plus Graphics G1 (`i915`)

## Honest Fresh vs 15-Hour Soak Comparison (Including `VmSwap`!)
Kernel paging alone can artificially depress `VmRSS`. Measuring **both** `VmRSS` and `VmSwap` from `/proc/<pid>/status` gives the true footprint:

| Process | Fresh RC1 RSS | 15h Soak `VmRSS` | 15h Soak `VmSwap` | **Total (`RSS+Swap`)** | Delta vs Fresh |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `picom` (`v13`, PID `36203`) | `119.9 MB` | `62.0 MB` | `6.5 MB` | **`68.5 MB`** | `-51.4 MB` *(texture cache released)* |
| `dynamic_island` (PID `48884`) | `79.6 MB` | `67.4 MB` | `11.3 MB` | **`78.7 MB`** | `-0.9 MB` |
| `liquid_dock` (PID `48886`) | `73.1 MB` | `62.0 MB` | `12.4 MB` | **`74.4 MB`** | `+1.3 MB` |
| `cursor_scaler` (PID `48888`) | `64.0 MB` | `42.3 MB` | `18.1 MB` | **`60.4 MB`** | `-3.6 MB` |
| `evdev_daemon` (PID `48889`) | `28.7 MB` | `19.4 MB` | `9.3 MB` | **`28.7 MB`** | `0.0 MB` |
| `status_pill` (PID `58428`) | `72.9 MB` | `70.2 MB` | `0.0 MB` | **`70.2 MB`** | `-2.7 MB` |
| **Core 6 Subtotal** | **`438.2–440.2 MB`** | `323.3 MB` | `57.6 MB` | **`380.9 MB`** | **`-59.3 MB` (no leak)** |
| **Python 5 Subtotal** | **`318.3–320.2 MB`** | `261.3 MB` | `51.1 MB` | **`312.4 MB`** | **`-7.8 MB` (no leak)** |

*(Initial Phase 1 baseline was `581.3 MB` across 8 permanent processes; net fresh reduction is `-141.1 MB` / `-24.3%`.)*

## Measured Interaction Latencies
- **Live settings reload (`6/6` IPC):** **`8.1 ms`**
- **Dynamic Island `12×` tab cycle delta:** **`+0.00 MB`**
- **Task View cold open:** **`425 ms`**
- **Control Center cold open (after `180s` reap):** **`2,290 ms`** (`BUG-UAT-01`, P3 tradeoff vs ~`90 MB` RAM)
- **System RAM available (`free -h`):** **`3.9 GiB`** of `7.5 GiB`
- **CPU idle:** `0.0–0.1%` per Python daemon, `~0.1–2.8%` `picom`
- **Not measured:** Physical reboot-to-ready time, suspend/resume recovery latency, video playback tearing.
