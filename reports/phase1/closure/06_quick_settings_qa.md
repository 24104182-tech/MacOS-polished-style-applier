# Phase 1 Closure — 06 Quick Settings End-to-End QA

**Date:** 2026-12-25 +05:30  
**Scope:** End-to-end controller & state read-back verification (safe non-disruptive testing; active network/power never interrupted).

| Control | Initial State | Action Performed | System Result | Read-Back Result | Error Handling | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **Wi-Fi** | `enabled=True`, `'Sridharan_4G'` (`58%`) | Read state + list networks (`rescan=False`); active network preserved | Connected, `1` active SSID listed | Matches NetworkManager | No passwords logged/exposed | **PARTIAL** *(toggle/reconnect skipped to avoid disconnecting network)* |
| **Bluetooth** | `available=True`, `powered=True`, `paired=[]` | Read BlueZ controller & paired list | `powered=True` | Matches `bluetoothctl` | Graceful when unpaired | **PARTIAL** *(toggle skipped; no paired device available)* |
| **Airplane Mode** | `False` | Read radio state (`rfkill`/NM) | `False` | Matches system | Safe radio check | **PARTIAL** *(toggle skipped to avoid disconnecting network)* |
| **Volume & Mute** | `74%`, `muted=False` | `set_volume(70)` → `toggle_mute()` → `toggle_mute()` → restore `74%` | PipeWire `wpctl` applied | `70%` → `muted=True` → `muted=False` → `74%` | `-l 1.0` clamp, auto-unmute | **PASS** |
| **Brightness** | `25%` (`brightnessctl`, `eDP-1`) | `set_percent(30)` → restore `25%` | `intel_backlight` updated | `30%` → `25%` | sysfs/`xrandr` fallbacks | **PASS** |
| **Night Light** | `enabled=False` (`xgamma`) | `set_enabled(True)` → `set_enabled(False)` | `xgamma` returned `0` | `state=True` → `state=False` | Graceful fallback if missing | **PASS** |
| **Battery** | `35.0%`, `Discharging` (`BAT0`) | Live sysfs/UPower read | Present, discharging | `35.0%` | Handles AC desktops gracefully | **PASS** *(read-only)* |
| **Notifications & DND** | `daemon_running=True`, `dnd=False` | `_set_dnd_enabled(True)` → restore `False` | `xfce4-notifyd` `/do-not-disturb` created & updated | `read=True` → `read=False` | Safe xfconf creation | **PASS** |
| **Power Actions** | Binaries checked | `shutil.which` only (**never executed**) | `xflock4`, `systemctl`, `xfce4-session-logout` present | All 3 found | Uses native confirmation dialog | **BLOCKED** *(execution unsafe during automated test)* |

## Summary
- **PASS:** 5 (`Volume & Mute`, `Brightness`, `Night Light`, `Battery`, `Notifications & DND`)
- **PARTIAL:** 3 (`Wi-Fi`, `Bluetooth`, `Airplane Mode` — intentionally non-disruptive read-only)
- **BLOCKED:** 1 (`Power Actions` — intentionally not executed)
- **FAIL:** 0
