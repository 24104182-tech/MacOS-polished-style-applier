# KaliOS Sonoma Edition — System Performance Audit (Baseline)

Measured live on **2026-12-24 14:31 IST** before optimization.

## Hardware & OS Profile

| Component | Measured Value |
|---|---|
| CPU | Intel Core i3-1005G1 (4 threads, 1.20–3.40 GHz) |
| Load Average (1m / 5m / 15m) | `2.26 / 2.23 / 1.95` |
| CPU Package Temp | `55.0 °C` (`acpitz`: `53.0 °C`) |
| RAM | `7.5 GiB` total · `4.4 GiB` used · `3.1 GiB` available |
| Swap | `7.7 GiB` total · `392 KiB` used |
| Disk (`/`) | `226 G` total · `36 G` used (`17%`) · `178 G` free |
| GPU | Intel Iris Plus Graphics G1 (Ice Lake, rev 07) |
| Display | `x11` (`:0.0`), `1366×768` (`eDP-1`) |
| Active Compositor | Picom `v13` (`xfwm4 /general/use_compositing = false`, **no conflict**) |
| KaliOS Cache / Data / Config | `120K` runtime · `2.0M` data/backups · `12K` config |

## Baseline Process Footprint

| Process | PID | CPU % | RSS (MB) | Key Finding |
|---|---:|---:|---:|---|
| `picom` | 42680 | 3.5% | 117.1 MB | Global `blur-background = true` with `dual_kawase` strength `8` blurred **all** translucent windows |
| `dock.liquid_dock` | 52792 | 1.9% | 84.0 MB | Un-debounced `Wnck` window list refreshes + repeated `set_wmclass` warnings |
| `dynamic_island.main` | 52791 | 1.7% | 89.3 MB | Polled `nmcli`/`bluetoothctl`/`wpctl`/`upower`/`dbus` every `2.0s` + redrew clock every `1.0s` + wallpaper check every `3.0s` |
| `task_view.main` | 52794 | 1.1% | 89.8 MB | Pre-warmed continuously in RAM even when closed |
| `cursor_scaler.shake_cursor` | 52793 | 0.9% | 64.6 MB | Continuous `33Hz` pointer check (idle overlay hidden) |
| `gestures.gesture_manager --daemon` | 52796 | 0.5% | 82.8 MB | Imported `gi`/`Gtk`/`Wnck` inside the long-lived `evdev` listener on first swipe |
| `control_center.main` | 52795 | 0.1% | 65.1 MB | Pre-warmed continuously in RAM even when closed |
| **Total KaliOS Stack** | **7 procs** | **9.7%** | **592.8 MB** | High idle memory & unnecessary subprocess churn |

## Baseline IPC Latency

| Endpoint | Roundtrip |
|---|---:|
| Dynamic Island (`status`) | `0.42 ms` |
| Task View (`status`) | `0.25 ms` |
| Control Center (`status`) | `0.22 ms` |

## Root Causes of Slowness Identified

1. **Global Picom `dual_kawase` strength `8` blur** applied across all windows instead of only KaliOS glass surfaces, straining the i3 Ice Lake integrated GPU.
2. **Always-resident `task_view` (`89.8 MB`) and `control_center` (`65.1 MB`)** sitting idle in RAM even when never opened.
3. **`gesture_daemon` memory bloat (`82.8 MB`)** caused by importing GTK3/Wnck inside the long-lived `evdev` process.
4. **Subprocess polling storm in `dynamic_island`** (`nmcli`, `bluetoothctl`, `wpctl`, `upower`, `xfconf-query`, `xrandr`) running every `2–3s` even when collapsed.
5. **Unnecessary 1Hz Cairo clock redraws** even with `show_seconds = false`.
6. **Prior historical error check:** The `Another composite manager is already running` conflict is **resolved** (`xfwm4 /general/use_compositing = false`, single `picom` PID `42680`). The earlier `TypeError: set_source_rgba` in `dynamic_island.log` (14:01) is already fixed.
