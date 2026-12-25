# Phase 1 — Dynamic Island Test Report

**Captured:** 2026-12-25 +05:30  
**Process:** `PID 1933` (`/usr/bin/python3 -m dynamic_island.main`)  
**Log:** `162 bytes` (1 INFO line for auto wallpaper palette; `0` errors/warnings)  
**Overall Status:** **VERIFIED** (1 minor race bug noted: `BUG-DI-01`)

## Telemetry & Monitor Verification (Live IPC)
| Monitor | Live Reading | Status |
| :--- | :--- | :---: |
| CPU | `16.7%–17.0%` | **VERIFIED** |
| RAM | `50.6%–50.9%` | **VERIFIED** |
| CPU Temp | `51.0°C` | **VERIFIED** |
| Network | Connected (`wlan0`, `Sridharan_4G`) | **VERIFIED** |
| Battery | Present, `41.0%` (`Discharging`) | **VERIFIED** |
| Audio | Available, `74%` (PipeWire `wpctl`), async coalesced slider + mute click + scroll | **VERIFIED** |
| Media (MPRIS2) | Gracefully reports `available=False`, `status='Stopped'` when no player active | **VERIFIED** |
| Composited ARGB | `composited: True` | **VERIFIED** |
| Wallpaper Palette | Auto-extracted `tint=#3D191C`, `accent=#C73740`, `rim=#F5BFC2` | **VERIFIED** |

## Repeated Stress Test (5× Expand/Collapse + Tab Switch + 3× Trio Sync)
- **IPC latency:** `0.6 ms`
- **RSS before → after:** `94,900 KB` → `94,944 KB` (`+44 KB`, no memory leak observed)
- **CPU %:** `0.7%` steady-state
- **Trio sync (`dynamic_island` + `status_pill` + `liquid_dock`):** `3/3` cycles returned `show=True`, `hide=True`

### Bug Logged During Repeated Test
- **`BUG-DI-01` (Minor):** During rapid `collapse → 150ms → expand(tab)` cycling, cycles 4 (`media`) and 5 (`overview`) reported `tab=network` at `+180ms` because `set_expanded(True, tab)` was queued behind the `260ms` collapse animation.
  - **Root cause:** `GLib.idle_add` execution + collapse animation guard timing.
  - **Status:** **NOT FIXED** (deferred to Phase 1 polish/Phase 2; does not affect normal human click speed).

## Polling & Lifecycle Architecture
- Split polling: lightweight local `/proc` & sysfs reads every `3.5s` collapsed / `2.5s` expanded; slower CLI/D-Bus probes (`nmcli`, `bluetoothctl`, `wpctl`, `MPRIS2`) every `12s` collapsed / `3.5s` expanded.
- Clock redraws only when displayed minute changes.
- Clean single-instance PID handling (`exclude_self=True`).
- Logout/reboot persistence: **NOT TESTED** in this run (`kalios-sonoma.desktop` verified present).
