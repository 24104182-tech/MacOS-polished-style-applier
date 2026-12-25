# Configuration Inventory & Reference

## 1. Authoritative Configuration Files

| File Path | Controls | Notes |
| :--- | :--- | :--- |
| `config/default_config.json` | Schema, safe defaults, validation baseline | Authoritative defaults |
| `~/.config/kalios-sonoma/settings.json` | Active user overrides (mode `0600`) | Authoritative runtime config |
| `config/settings.json` | Repo template synced from `default_config.json` | Not read directly at runtime |
| `~/.config/kalios-sonoma/picom.conf` | KaliOS-generated Picom v13 config | Copied to `~/.config/picom/picom.conf` |
| `~/.config/picom/picom.conf` | Active Picom config loaded at login | Byte-identical to KaliOS config |
| `~/.config/autostart/kalios-sonoma.desktop` | XFCE login autostart entry | Runs `scripts/start.sh` (`Delay=2`) |
| `~/.config/gtk-3.0/settings.ini` | GTK 3 theme, icon, font, cursor, buttons | Synced by `core/theme_manager.py` |
| `~/.config/gtk-4.0/settings.ini` | GTK 4 icon, font, cursor, buttons, dark pref | Synced by `core/theme_manager.py` |
| `~/.config/qt5ct/qt5ct.conf` | Qt5 style, palette, icons (`QT_QPA_PLATFORMTHEME=qt5ct`) | Stock Kali dark (`Flat-Remix-Blue-Dark`) |
| `~/.config/qt6ct/qt6ct.conf` | Qt6 style, palette, icons | Stock Kali dark (`Flat-Remix-Blue-Dark`) |
| `~/.config/touchegg/touchegg.conf` | Generated Touchégg config (if later installed) | Reference config |
| `~/.config/libinput-gestures.conf` | Generated libinput-gestures config | Reference config |
| `gestures/gestures.conf` | Default project gesture mapping template | Reference template |
| `dock/plank_config/settings.ini` | Legacy Plank settings template | Unused while `use_liquid_dock = true` |

## 2. Environment Variables (Reference Session)

| Variable | Observed Value | Purpose |
| :--- | :--- | :--- |
| `DISPLAY` | `:0.0` | Active X11 display |
| `XDG_SESSION_TYPE` | `x11` | Confirms X11 backend |
| `XDG_CURRENT_DESKTOP` | `XFCE` | Triggers XFCE autostart (`OnlyShowIn=XFCE`) |
| `XDG_RUNTIME_DIR` | `/run/user/1000` | Hosts private `0600` IPC sockets & PIDs |
| `QT_QPA_PLATFORMTHEME` | `qt5ct` | Selects Qt5 theming plugin |

## 3. Keyboard Shortcuts (Active, Conflict-Free)

| Binding | Channel | Action |
| :--- | :--- | :--- |
| `Super+Tab` | `/commands/custom` | Open Task View (`gestures.gesture_manager --action task-view`) |
| `Super+D` | `/commands/custom` | Show Desktop (`--action show-desktop`) |
| `Super+A` | `/commands/custom` | Toggle Control Center (`--action control-center`) |
| `Ctrl+Alt+Left` | `/commands/custom` | Previous Virtual Desktop (`--action prev-desktop`) |
| `Ctrl+Alt+Right` | `/commands/custom` | Next Virtual Desktop (`--action next-desktop`) |
| `Alt+Tab` | `/xfwm4/custom` | Native XFWM4 window cycling (preserved) |

*(Colliding `/xfwm4/custom` duplicates for `<Super>Tab`, `<Super>d`, `<Primary><Alt>Left/Right` were cleared during Phase 4.)*

## 4. Three-Finger Touchpad Gestures (`gestures/evdev_daemon.py`)

| Gesture | Default Action | Config Keys (`gestures.*`) |
| :--- | :--- | :--- |
| Swipe Down | `show-desktop` | `swipe_down`, `swipe_down_enabled` |
| Swipe Up | `task-view` | `swipe_up`, `swipe_up_enabled` |
| Swipe Left | `next-desktop` | `swipe_left`, `swipe_left_enabled` |
| Swipe Right | `prev-desktop` | `swipe_right`, `swipe_right_enabled` |

Tuning: `sensitivity` (`1.0`), `threshold_px` (`120`), `debounce_ms` (`420`).

## 5. Key `settings.json` Options & Validation Bounds

| Section | Key | Default | Valid Range |
| :--- | :--- | :--- | :--- |
| `appearance` | `mode` / `icon_theme_dark` / `auto_wallpaper_theme` | `"dark"` / `"WhiteSur-dark"` / `true` | `dark`/`light`, str, bool |
| `dynamic_island` | `width` / `height` / `intellihide` | `420` / `48` / `true` | `220..900` / `32..96` / bool |
| `effects` | `profile` / `blur_strength` | `"balanced"` / `4` | `performance`/`balanced`/`premium`, `0..20` |
| `dock` | `hide_mode` / `use_liquid_dock` / `disable_xfce_panel` | `"autohide"` / `true` / `true` | enum, bool, bool |
| `task_view` | `preview_refresh_s` / `card_width` | `4.0` / `280` | `1.0..30.0` / `180..420` |
| `control_center` | `position` / `width` / `pill_intellihide` | `"top-right"` / `640` / `true` | `top-right`/`bottom-right`, `280..760`, bool |
| `system` | `preload_overlays` / `overlay_idle_exit_s` | `false` / `180` | bool, `0..3600` (`0` = never exit) |

## 6. Security Notes

- `~/.config/kalios-sonoma/settings.json` is mode `0600` and contains **no passwords, tokens, or API keys**.
- Corrupt JSON is automatically backed up to `settings.json.corrupt` and falls back to `config/default_config.json`.
