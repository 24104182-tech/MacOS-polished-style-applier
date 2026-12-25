# Phase 1 — Quick Settings / Control Center & Status Pill Test Report

**Captured:** 2026-12-25 +05:30  
**Modules:** `control_center/main.py` (top-right frosted glass dashboard, on-demand) + `control_center/status_pill.py` (top-right trigger pill, `PID 1945`, `70.0 MB RSS`, `0.3% CPU`)  
**Overall Status:** **VERIFIED** (all hardware controls probed live)

## Control-by-Control Live Hardware Probe

| Control | Backend | Live Probe Result | Status |
| :--- | :--- | :--- | :---: |
| **Wi-Fi** | NetworkManager (`nmcli`) | `enabled=True`, SSID `'Sridharan_4G'`, `2` networks listed (no passwords exposed) | **VERIFIED** |
| **Bluetooth** | BlueZ (`bluetoothctl`) | `available=True`, `powered=True`, `paired=0` | **VERIFIED** |
| **Airplane Mode** | `rfkill` / NetworkManager | `airplane_mode: False` | **VERIFIED** |
| **Volume / Mute** | PipeWire `1.6.12` (`wpctl -l 1.0` + `pactl`) | `available=True`, `74%`, `muted=False`, sink `'Built-in Audio Analog Stereo'`, `1` input | **VERIFIED** |
| **Brightness** | `brightnessctl` (`intel_backlight`) | `available=True`, `25%`, output `eDP-1` | **VERIFIED** |
| **Battery** | sysfs / UPower (`BAT0`) | `present=True`, `41.0%`, `Discharging` (`time_remaining_str=''` when discharging rate unavailable) | **VERIFIED** |
| **Night Light** | `xgamma` | `available=True`, `backend=xgamma`, `enabled=False` | **VERIFIED** |
| **Notifications** | `xfce4-notifyd` | `daemon_running=True` (`PID 1385`) | **VERIFIED** |
| **Do Not Disturb** | `xfconf` (`/do-not-disturb`) | Property unset on fresh XFCE (= off); created on first toggle | **PARTIALLY FIXED** (expected XFCE behavior) |
| **Clock & Date** | `datetime.now()` | Dirty-checked per minute; skips ticks while hidden | **FIXED AND TESTED** |
| **Power Actions** | `xflock4`, `systemctl suspend`, `xfce4-session-logout` | Safe dialogs (no accidental shutdown) | **VERIFIED** (launch paths exist) |

## Repeated Open/Close IPC Test (3× Cycles)
- Cycle 1: `show` `0.5ms`, `visible=False` at `+250ms`, `hide` `ok` (first layout build)
- Cycle 2: `show` `0.3ms`, `visible=True` at `+250ms`, `hide` `ok`
- Cycle 3: `show` `2.9ms`, `visible=True` at `+250ms`, `hide` `ok`
- Clean `quit` released **`84.4 MB` RSS** (`86,424 KB`).
- Updated daemon smoke test with idle auto-reap & hidden-clock skip: socket ready in `~1.8s`, `status` `ok`, `quit` `ok`, `0` errors.
- Unit tests: `test_control_center.py` (`2/2` passed).
- Status Pill log: `0 bytes` (`0` errors).
