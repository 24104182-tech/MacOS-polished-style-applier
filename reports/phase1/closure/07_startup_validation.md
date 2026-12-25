# Phase 1 Closure — 07 Startup & Login Validation

**Date:** 2026-12-25 +05:30

## Automated Startup Inspection
| Item | Status | Observed Evidence |
| :--- | :---: | :--- |
| Picom starts exactly once | **PASS** | `1` instance (`PID 1383`, parent `xfce4-session`, `/etc/xdg/autostart/picom.desktop`) |
| XFWM4 compositing disabled | **PASS** | `/general/use_compositing = false` |
| Dynamic Island startup | **PASS** | `scripts/start.sh` spawns single instance (`exclude_self=True`) |
| Status Pill startup | **PASS** | `scripts/start.sh` spawns single instance |
| Liquid Glass Dock startup | **PASS** | `scripts/start.sh` spawns single instance & retires legacy `xfce4-panel` |
| Gesture daemon startup | **PASS** | `scripts/start.sh` launches `gestures.evdev_daemon` when `evdev` + readable |
| Overlay preload behavior | **PASS** | `preload_overlays=false` → `task_view` & `control_center` not launched at login |
| PID guards prevent duplicates | **PASS** | `scripts/process_audit.sh` → `duplicate issues: 0` |
| Autostart desktop file valid | **PASS** | `~/.config/autostart/kalios-sonoma.desktop` (`X-GNOME-Autostart-Delay=2`, `OnlyShowIn=XFCE`) |
| Legacy `xfce4-panel` retired | **PASS** | `0` running instances; backup at `panel1_clear_20261224_193049/` |
| Logout / Reboot Persistence | **NOT TESTED** | Cannot safely reboot active user session automatically |

## Manual Reboot / Login Verification Checklist (For User Sign-Off)
1. Save all open work.
2. Reboot the system manually.
3. Log in to XFCE normally.
4. Wait ~5 seconds for `X-GNOME-Autostart-Delay=2` + `start.sh` to settle.
5. Verify **Dynamic Island** (top-center), **Status Pill** (top-right), and **Liquid Glass Dock** (bottom-center) appear cleanly, with **no legacy XFCE Panel 1**.
6. Test all 4 three-finger touchpad swipes (`down`, `up`, `left`, `right`).
7. Open **Task View** (`Super+Tab` or swipe up) and press `Escape` to close.
8. Open **Control Center** (`Super+A` or click top-right Status Pill) and check Wi-Fi/Volume/Brightness/Battery.
9. Run `bash /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/compositor_check.sh`.
10. Run `bash /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/process_audit.sh` (confirm `duplicate issues: 0`).
11. Inspect `/run/user/1000/kalios-sonoma/*.log` for any errors.
12. Record approximate login-to-ready time.
