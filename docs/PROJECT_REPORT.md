# KaliOS — Sonoma Edition · Project Report

**Generated:** 2026-12-25  
**Project Root:** `/home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma`  
**Status:** Active on live desktop · **18/18 unit tests passing** · **0 errors in runtime logs**

---

## 1. Target System & Environment Snapshot

| Property | Measured Value |
| :--- | :--- |
| **OS** | Kali GNU/Linux Rolling |
| **Desktop Environment** | XFCE 4.20 (`xfce4-panel 4.20.8`) |
| **Compositor** | Picom `v13` (`glx`, `vsync = true`, `use-damage = true`, `unredir-if-possible = true`) |
| **Python / Toolkit** | Python `3.14.10`, GTK `3.0` + Cairo (`gir1.2-gtk-4.0` not installed) |
| **CPU** | Intel Core i3-1005G1 @ 1.20 GHz (4 threads) |
| **GPU** | Intel Iris Plus Graphics G1 (Ice Lake) |
| **Display** | `eDP-1` · `1366×768` (single active monitor) |
| **Memory** | `7.5 GiB` total · `3.4 GiB` used · `4.0 GiB` available · `7.7 GiB` swap (`0B` used) |
| **Audio** | PipeWire `1.6.12` + WirePlumber (`wpctl` & `pactl` available) |
| **Touchpad** | Multitouch evdev (`python3-evdev`), live 3-finger swipes active |
| **Brightness** | `intel_backlight` via `brightnessctl` (+ `xrandr` fallback) |
| **Active Theme / Icons** | `WhiteSur-Dark-blue` / `WhiteSur-dark` (XFCE) |
| **Window Controls** | Right-side 3-button layout (`O|HMC`, `Windows-10` theme, `icon,menu:minimize,maximize,close`) |
| **Active Wallpaper** | `/home/vimal/wallpapers/gears-of-war-e-day-7680x4320-27752.png` |
| **Auto-Extracted Palette** | `tint=#3D191C` · `accent=#C73740` · `rim=#F5BFC2` |

---

## 2. Project Metrics

| Metric | Value |
| :--- | :--- |
| **Total Files** (excl. `__pycache__`) | `137` |
| **Total Python LOC** | `12,429` lines |
| **Project Disk Size** | `7.9 MB` (includes preview/live screenshots in `assets/images/`) |
| **Backup Disk Size** | `272 KB` (`~/.local/share/kalios-sonoma/backups/`) |
| **Unit Tests** | `18 / 18` passed (`3.818s`, `unittest discover -s tests`) |
| **Version Control (Git)** | **Not initialized** (no `.git` directory yet) |
| **Legacy `xfce4-panel`** | Cleanly retired (`0` running instances; backup saved) |

---

## 3. Feature Status Matrix

| Component | Status | Live Verified | Notes |
| :--- | :---: | :---: | :--- |
| **Dynamic Island** (top-center pill) | Working | Yes | Frameless ARGB pill, click-through input mask, drag-to-move, collapsed + 4 expanded tabs (`Overview`, `System`, `Network`, `Media`), wallpaper-adaptive palette, async volume slider + live `%`, mute click, scroll volume, intellihide |
| **Top-Right Status Pill** | Working | Yes | `344×34px` Liquid Glass pill (`Wi-Fi`, `BT`, `Audio %`, `Battery %`, `Clock`, `CC glyph`, `Power`), scroll volume, click toggles Control Center, Picom `dual_kawase` blur |
| **Liquid Glass Dock** (bottom-center) | Working | Yes | Standalone GTK 3 + Cairo floating dock, cosine-wave hover zoom, `Wnck` active-app dots, true `autohide` (tucks to slim bottom-center bar), fixed `Antigravity IDE` `Path=` launcher |
| **Synchronized Panel Trio** | Working | Yes | `core/panel_sync.py` links `Dynamic Island` + `Status Pill` + `Liquid Dock` — hovering any one reveals all three; leaving tucks all three with safety timers |
| **Legacy XFCE Panel 1 Removal** | Working | Yes | Backed up to `panel1_clear_20261224_193049/`, cleanly stopped via `xfce4-panel --quit`, auto-retired by `scripts/start.sh` while `disable_xfce_panel: true` |
| **Control Center Dashboard** (top-right) | Working | Yes | Frosted glass 2-column dashboard (`680×551px`), warm amber `#F5A14B` monochrome symbolic toggles (`Wi-Fi`, `BT`, `Sound`, `DND`, `Night`, `Air`), async `Volume` & `Brightness` sliders, `Recent Apps`, `Media (MPRIS2)`, `Clock/Metrics`, `Power` (`Lock/Sleep/Restart/Power Off`), expandable `Wi-Fi / BT / Audio / Notifications` drawers |
| **Task View** (window overview) | Working | Yes | Full-screen glass overview (`Super+Tab` / swipe up), cached thumbnails, 4 virtual desktops strip, search, keyboard nav |
| **3-Finger Touchpad Gestures** | Working | Yes | Built-in `gestures/evdev_daemon.py` (no `touchegg` in Kali repo). Today's log confirms physical 3-finger `swipe down -> show-desktop` and `swipe up -> task-view` firing live |
| **Shake Cursor Overlay** | Working | Yes | Click-through Cairo cursor scaler (`33Hz` throttled, jitter filter, hard-hide offscreen after idle) |
| **Picom v13 Compositor & Profiles** | Working | Yes | Scoped per-window `dual_kawase` blur ONLY on KaliOS glass surfaces (`global blur-background = false`). 3 working profiles (`performance`, `balanced`, `premium`) with live restart & CLI switcher |
| **Wallpaper-Adaptive Theme** | Working | Yes | `WallpaperThemeWatcher` auto-extracts tint, accent, and specular rim colors from active desktop wallpaper every `12s` |
| **KaliOS Settings App** | Working | Yes | 9-tab GTK 3 GUI (`Appearance`, `Dynamic Island`, `Gestures & Nav`, `Task View`, `Control Center`, `Effects & Picom`, `Top Menu Bar`, `Dock`, `System & Recovery`) with profile sync & live restart |
| **Floating Top Menu Bar** (optional) | Implemented | Disabled | `top_bar/bar.py` exists (`enabled: false` by default to avoid conflict with Dynamic Island) |
| **Plank Dock Support** (legacy/alt) | Implemented | Disabled | `dock/plank_manager.py` kept as fallback; replaced by `liquid_dock.py` |
| **Diagnostics & Repair Scripts** | Implemented | Verified | 11 shell scripts in `scripts/` |

---

## 4. Architecture & Module Inventory

### Core Infrastructure (`core/` — `1,556` LOC)
| File | LOC | Responsibility |
| :--- | ---: | :--- |
| `core/__init__.py` | 37 | Paths, runtime dir (`$XDG_RUNTIME_DIR/kalios-sonoma`), socket constants |
| `core/config_manager.py` | 297 | JSON config loader, deep merge, schema constraints/clamping, corrupt-file recovery |
| `core/process_manager.py` | 169 | Single-instance PID management (`exclude_self=True`), module spawning, IPC client |
| `core/panel_sync.py` | 49 | Synchronized `sync_show`/`sync_hide` broadcast across Island, Status Pill, Dock, Top Bar |
| `core/system_detector.py` | 392 | OS, XFCE, Picom, GPU, display, scaling, and dependency detection |
| `core/theme_manager.py` | 287 | Theme/icon fallback resolution, GTK/XFCE apply, backup hooks |
| `core/wallpaper_palette.py` | 263 | Dominant color extraction & `WallpaperThemeWatcher` daemon |
| `core/autostart_manager.py` | 70 | User-level `~/.config/autostart/kalios-sonoma.desktop` management |

### Dynamic Island (`dynamic_island/` — `3,890` LOC)
| File | LOC | Responsibility |
| :--- | ---: | :--- |
| `dynamic_island/ui.py` | 1,868 | Main GTK 3 + Cairo window, collapsed/expanded UI, 4 tabs, async volume, drag, intellihide |
| `dynamic_island/widgets.py` | 641 | Shared Cairo primitives (glass pill, liquid glass, rings, sparklines, icons) |
| `dynamic_island/main.py` | 198 | Daemon entry, Unix IPC server, `WallpaperThemeWatcher` wiring |
| `dynamic_island/system_monitor.py` | 201 | `/proc/stat`, `/proc/meminfo`, disk, CPU temp, load average |
| `dynamic_island/network_monitor.py` | 188 | Interface, SSID, IP, signal strength, RX/TX speeds |
| `dynamic_island/media_monitor.py` | 181 | MPRIS2 D-Bus metadata & playback controls |
| `dynamic_island/battery_monitor.py` | 166 | UPower / sysfs battery percentage, charging state, ETA |
| `dynamic_island/audio_monitor.py` | 138 | PipeWire (`wpctl -l 1.0`) & PulseAudio (`pactl`) volume/mute/sink |
| `dynamic_island/animations.py` | 129 | Reusable easing engine (`ease_out_cubic`, `ease_out_back`, fps cap) |
| `dynamic_island/notifications.py` | 83 | In-island transient notification queue & expiry bar |
| `dynamic_island/bluetooth_monitor.py` | 64 | BlueZ / `bluetoothctl` powered state & connected device |

### Control Center & Status Pill (`control_center/` — `2,338` LOC + `226` CSS)
| File | LOC | Responsibility |
| :--- | ---: | :--- |
| `control_center/main.py` | 1,069 | Top-right frosted dashboard, Ref 1 card grid, async sliders, detail drawers, IPC |
| `control_center/status_pill.py` | 666 | Top-right glass status pill, live indicators, scroll volume, synchronized trio hide/show |
| `control_center/styles.css` | 226 | Dark frosted glass styling, `#F5A14B` warm amber toggles & thick pill sliders |
| `control_center/brightness.py` | 109 | `brightnessctl` / sysfs / `xrandr` brightness control |
| `control_center/wifi.py` | 97 | `nmcli` Wi-Fi radio, list, connect/disconnect (no passwords logged) |
| `control_center/bluetooth.py` | 78 | `bluetoothctl` power, paired/connected devices, connect/disconnect |
| `control_center/night_light.py` | 59 | `sct` / `gammastep` / `redshift` / `xgamma` warm tint toggle |
| `control_center/notifications.py` | 42 | Notification daemon check & cached history |
| `control_center/audio.py` | 30 | `AudioMonitor` subclass adding `pactl` input listing |
| `control_center/battery.py` | 12 | Wrapper around `dynamic_island.battery_monitor` |

### Dock, Task View, Gestures, Compositor & Others
| Module | Key Files (LOC) | Notes |
| :--- | :--- | :--- |
| `dock/` | `liquid_dock.py` (938), `plank_manager.py` (177), `plank_config/settings.ini` (22) | True floating gap (`10px`), pointer-driven `autohide`, desktop launcher discovery |
| `task_view/` | `overview.py` (360), `main.py` (141), `window_manager.py` (122), `styles.css` (116), `desktop_manager.py` (107), `window_preview.py` (70) | Full-screen EWMH/Wnck overview with cached window previews |
| `gestures/` | `gesture_manager.py` (293), `gesture_detector.py` (167), `evdev_daemon.py` (103), `gesture_config.py` (60), `gestures.conf` (38) | Pure-Python `evdev` 3-finger swipe daemon + Touchégg/libinput configs |
| `compositor/` | `compatibility.py` (419), `picom.conf` (55), `picom-xrender.conf` (55) | Picom v13 `rules:` generator, 3 profiles, `--profile` CLI, XRender fallback |
| `settings_app/` | `main.py` (506) | 9-page dark GTK 3 Settings window |
| `cursor_scaler/` | `shake_cursor.py` (280) | Click-through CachyOS/macOS-style shake-to-magnify cursor |
| `top_bar/` | `bar.py` (317) | Optional translucent top menu bar |
| `integration/` | `xfce.py` (45), `network_manager.py` (41), `autostart.py` (34), `dbus_manager.py` (16), `picom.py` (12) | XFCE shortcuts (`Super+Tab`, `Super+D`, `Super+A`, `Ctrl+Alt+Left/Right`), Airplane Mode |
| `themes/` | `generate_wallpaper.py` (142), `kalios-sonoma.css` (86), `xfwm4_sonoma.sh` (19), `kalios-logo.svg` (18), `kalios-design-system.css` (14) | Wallpaper generator & GTK/XFWM4 theme helpers |
| `scripts/` | `start.sh`, `stop.sh`, `restart.sh`, `diagnostics.sh`, `full_diagnostics.sh`, `performance_monitor.sh`, `process_audit.sh`, `compositor_check.sh`, `gesture_check.sh`, `repair.sh`, `restore_backup.sh` | Lifecycle, diagnostics, repair & emergency rollback |
| `tests/` | `test_core.py` (157), `run_visual_tests.py` (197), `test_gestures.py` (45), `test_control_center.py` (36), `test_system_integration.py` (28), `test_task_view.py` (25) | 18 automated unit/integration tests + visual test harness |
| `docs/` | 8 existing markdown docs (`ARCHITECTURE`, `COMPATIBILITY_REPORT`, `CUSTOMIZATION`, `GESTURES_COMPATIBILITY_REPORT`, `INSTALLATION`, `PERFORMANCE_AUDIT`, `PERFORMANCE_BEFORE_AFTER`, `TROUBLESHOOTING`) | Documentation suite (plus this report) |
| Top-level | `install.sh` (168), `README.md` (74), `update.sh` (35), `uninstall.sh` (32), `LICENSE` (21), `requirements.txt` (12) | Installer, updater, uninstaller |

---

## 5. Live Runtime Footprint (Measured 2026-12-25 18:36)

| PID | Process | CPU % | RSS (MB) | Role |
| ---: | :--- | ---: | ---: | :--- |
| `1933` | `dynamic_island.main` | `1.9%` | `92.5 MB` | Always-on core |
| `1383` | `picom` | `2.2%` | `87.6 MB` | Always-on compositor (`balanced`) |
| `1944` | `dock.liquid_dock` | `3.0%` | `75.9 MB` | Always-on core |
| `1945` | `control_center.status_pill` | `0.6%` | `69.8 MB` | Always-on core |
| `1946` | `cursor_scaler.shake_cursor` | `1.2%` | `60.6 MB` | Always-on core |
| `1951` | `gestures.evdev_daemon` | `0.4%` | `28.6 MB` | Always-on core |
| `2188` | `control_center.main --show` | `1.0%` | `84.3 MB` | On-demand (remained resident after launch) |
| `4308` | `task_view.main --show` | `0.3%` | `80.8 MB` | On-demand (remained resident after launch) |

- **Core always-on subtotal (6 daemons):** `~415.0 MB` RSS
- **Current total (including 2 open/cached overlays):** `~580.1 MB` RSS (`8.6%` transient CPU sum during activity)
- **Runtime logs:**
  - `cursor_scaler.log`, `liquid_dock.log`, `status_pill.log`, `task_view.log`: `0 bytes` (clean)
  - `dynamic_island.log`: `162 bytes` (1 info line for auto wallpaper palette)
  - `gesture_daemon.log`: `871 bytes` (clean 3-finger swipe action logs)

---

## 6. Major Bugs Fixed Across Iterations

1. **Compositor conflicts & Picom v13 syntax:** Replaced legacy options with Picom v13 `rules:` syntax, scoped `blur-background` strictly to KaliOS glass surfaces, added safe XFWM4 fallback.
2. **Performance profiles not applying:** Fixed `settings_app/main.py` to sync Effects widgets on dropdown change, write both `~/.config/kalios-sonoma/picom.conf` and `~/.config/picom/picom.conf`, call `restart_picom()`, and reload Island + Dock. Added CLI `--profile`.
3. **Bottom dock stuck open & off-screen hover strip:** Changed default `hide_mode` to `"autohide"`, stopped matching `"KaliOS" in wname` against window titles, fixed tucked hover pill coordinate math (was drawn below `y=768`), added pointer-bounds safety check.
4. **Antigravity IDE launcher failure:** Parsed `Path=` from `.desktop` files so relative `./antigravity-ide` resolves to `/home/vimal/Antigravity/Antigravity IDE/antigravity-ide`.
5. **Legacy XFCE Panel 1 collision:** Backed up and retired `xfce4-panel` (`--quit` + `disable_xfce_panel: true` guard in `scripts/start.sh`).
6. **Top panel audio lag / dropped drags:** Moved `wpctl`/`pactl` volume calls to an async coalesced worker thread, preserved slider bounds during drag, added `0.9s` poll override window, added `-l 1.0` clamping + auto-unmute, and added live `%` / `Mute` readout.
7. **Control Center & Status Pill redesign:** Mounted frosted glass status pill at top-right, redesigned Control Center to match the 2-column Ref 1 layout with monochrome symbolic icons and warm amber `#F5A14B` accents, added `Wi-Fi / BT / Audio / Notifications` detail drawers, and synchronized `Status Pill` visibility with `Dynamic Island` and `Liquid Dock`.
8. **Window controls moved right:** Standardized right-side 3-button Windows layout (`O|HMC` / `icon,menu:minimize,maximize,close`) across XFWM4, xsettings, gsettings, GTK 3/4.
9. **Cursor scaler freeze:** Throttled to `33Hz`, added jitter filter, hard-hid overlay offscreen after `0.45s` idle + `display.flush()`.
10. **Network tab crash & Cairo artifacts:** Fixed nested `set_source_rgba` tuple, missing `cr.new_sub_path()` calls, and `fill()` vs `fill_preserve()` before `clip()`.
11. **PID self-check race condition:** Added `exclude_self=True` across daemon entrypoints.

---

## 7. Security, Backup & Recovery Posture

- **No root UI:** All desktop components run strictly as normal user `vimal`; `start.sh` explicitly refuses `id -u == 0`.
- **Safe IPC:** Unix domain sockets in `$XDG_RUNTIME_DIR/kalios-sonoma/` with mode `0600`.
- **No exposed secrets:** Wi-Fi module never logs or displays saved passwords.
- **Backups present:** `xfce4-panel.xml`, `panel1_clear_20261224_193049/`, `picom.conf.*.bak`, `gtk.css.*.bak`, `settings.json.*.bak`, `picom.desktop.*.bak`, and `pre_apply_*.json` snapshots.
- **Emergency rollback:** `scripts/restore_backup.sh` and `uninstall.sh` available to restore original XFCE state.

---

## 8. Known Issues & Prioritized Improvement Opportunities

Use this list to compare and decide what to tackle next:

### High Value / Quick Wins
1. **Idle auto-exit for on-demand overlays:** `task_view` (`80.8 MB`) and `control_center` (`84.3 MB`) currently remain resident in RAM forever after being opened once. Adding an optional idle self-exit (e.g., quit after `5 min` hidden) would immediately reclaim **`~165 MB` RAM**.
2. **Initialize Git repository:** No `.git` exists yet, making diffing/rollbacks between experiments harder. Initializing git with a `.gitignore` (excluding `__pycache__`, bulky screenshots if desired) gives clean history.
3. **Sync `icon_theme_dark` in user config:** Live XFCE uses `WhiteSur-dark`, while `~/.config/kalios-sonoma/settings.json` still records `"icon_theme_dark": "Adwaita"`. Re-running `apply_appearance()` after changing Settings could unexpectedly revert icons to Adwaita!
4. **Update stale project `config/settings.json`:** Keep only `config/default_config.json` as source of truth (or sync `config/settings.json`), since the project copy currently holds older pre-redesign keys.
5. **Prune old `pre_apply_*.json` backups:** There are currently `29` `pre_apply_*.json` files in `~/.local/share/kalios-sonoma/backups/` — add a cap (e.g., keep latest 5 + original pre-KaliOS snapshot).

### Architecture & Performance
6. **Modularize large UI files:** `dynamic_island/ui.py` (`1,868` LOC), `control_center/main.py` (`1,069` LOC), and `dock/liquid_dock.py` (`938` LOC) are getting large; splitting tabs/renderers/drawers into focused submodules will speed up maintenance and testing.
7. **Live Settings sync with Wallpaper & Profile CLI:** If Settings is already open while `compositor.compatibility --profile ...` or `WallpaperThemeWatcher` runs, Settings widgets don't auto-refresh until reopened.
8. **Shared wallpaper-adaptive accent in Control Center:** Currently Control Center uses fixed warm amber `#F5A14B` (matching Ref 1), whereas Dynamic Island/Dock/Status Pill use the wallpaper-extracted `#C73740` / `#F5BFC2` — optionally add a toggle: `Control Center accent: Amber / Follow Wallpaper`.
9. **First-read CPU % inside Control Center:** Even with `sys_mon.read()` primed in `__init__`, calling it milliseconds later can show `0%` briefly; add a `0.15s` delay before the first delta sample or show `…` until valid.
10. **Control Center DND persistence / status check:** `xfconf-query -c xfce4-notifyd -p /do-not-disturb` currently reports property does not exist until toggled once (normal XFCE default = off). Explicitly handle & sync with `xfce4-notifyd` UI if toggled externally.

### Polish & UX
11. **Media album art in Control Center:** Currently uses a styled gradient music-note tile; fetch real MPRIS `mpris:artUrl` (local file only, no remote untrusted fetching) when available.
12. **Power Off / Restart in-app styling:** Currently delegates to native `xfce4-session-logout` (safe, zero accidental shutdown), which could optionally match the frosted glass aesthetic.
13. **Multi-monitor testing:** Code supports primary/configured monitor geometry, but only single-monitor `1366×768` (`eDP-1`) has been live-tested.
14. **Documentation refresh:** `README.md`, `docs/ARCHITECTURE.md`, and `docs/PERFORMANCE_BEFORE_AFTER.md` can be updated to reflect the new `status_pill`, Ref 1 Control Center redesign, `disable_xfce_panel`, and synchronized trio behavior.
15. **Clean up temporary dev screenshots:** `assets/images/` contains `34` PNGs (`live_*.png`, `preview_*.png`) contributing most of the `7.9 MB` repo size — archive/prune old ones once no longer needed for comparison.
