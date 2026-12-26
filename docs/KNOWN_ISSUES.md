# Known Issues & Limitations

**Updated:** 2026-12-25 +05:30

## Open Low-Severity Items
| ID | Area | Description | Impact / Workaround |
| :--- | :--- | :--- | :--- |
| **`BUG-P4-05`** | Qt5 / Qt6 theming | `~/.config/qt5ct/qt5ct.conf` and `qt6ct.conf` use `Flat-Remix-Blue-Dark` & `Cantarell` (predates KaliOS) | Cosmetic only on Qt apps; Kali dark palette remains consistent |
| **`BUG-P4-06`** | XFWM4 / Autostart | `/general/workspace_names` holds 10 names for 4 workspaces; stock Kali `fix-old-genmon-config.desktop` appears in both autostart dirs | Harmless |
| **`ARCH-01`** | Code maintainability | Large UI modules: `dynamic_island/ui.py` (`1,912` LOC), `control_center/main.py` (`1,101` LOC), `dock/liquid_dock.py` (`938` LOC); `56` broad `except Exception:` blocks | Refactor candidate for future Phase 2 |

## Platform / Hardware Notes
- **`plank` not installed** on reference host → replaced by standalone `dock/liquid_dock.py`.
- **`touchegg` not in Kali Rolling repo** → replaced by built-in pure-Python `gestures/evdev_daemon.py`.
- **Hot corners** are not implemented.
- **Top bar (`top_bar/bar.py`)** is implemented but disabled by default to avoid overlapping Dynamic Island.
- **Power actions** delegate safely to native `xfce4-session-logout` / `xflock4` / `systemctl suspend` dialogs.

## Untested Manual Scenarios (Pending User Run)
- Full logout/reboot login-to-ready timing (`reports/phase1/closure/07_startup_validation.md`).
- Suspend/resume stability.
- External display hot-plug / multi-monitor positioning (`HDMI-1`, `DP-1..4` disconnected on reference host).
- Subjective browser scrolling & video playback tearing verification.
- Disruptive Wi-Fi disconnect/reconnect and Bluetooth pairing with a real paired device.


## Post-Release Phase 4 RC1 Update (2026-12-25)
- See [FINAL_BUG_REGISTER.md](FINAL_BUG_REGISTER.md) and [FINAL_RELEASE_SIGNOFF.md](FINAL_RELEASE_SIGNOFF.md) for the authoritative `v1.0.0-rc1` issue register (`0` P0, `0` P1, `0` P2, `4` P3 Low) and manual sign-off checklist.
