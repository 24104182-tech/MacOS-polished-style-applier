# KaliOS — Sonoma Edition · Dependency Audit

Checked via read-only `python3 -m core.dependency_check` (2026-12-26). Result: **`22 PASS, 4 WARNING, 0 FAIL`**.

## Required Runtime Dependencies (All PASS)
| Dependency | Status | Package / Detail |
| :--- | :---: | :--- |
| `python3` (`>= 3.10`) | **PASS** | `v3.14.10` |
| `gi` (`PyGObject`) | **PASS** | `python3-gi` |
| `cairo` | **PASS** | `python3-cairo` |
| `gi:Gtk-3.0`, `gi:Gdk-3.0` | **PASS** | `gir1.2-gtk-3.0` |
| `gi:GdkPixbuf-2.0` | **PASS** | `gir1.2-gdkpixbuf-2.0` |
| `xfce4-panel` | **PASS** | `/usr/bin/xfce4-panel` |
| `picom` | **PASS** | `/usr/bin/picom` (`v13`) |

## Optional / Feature Dependencies
| Dependency | Status | Purpose / Install Hint |
| :--- | :---: | :--- |
| `psutil`, `dbus`, `PIL`, `evdev` | **PASS** | Telemetry, MPRIS2, wallpaper palette, 3/4-finger gestures |
| `gi:Wnck-3.0` | **PASS** | Window tracking, intellihide, Task View, workspace dots |
| `xprop`, `xdotool`, `import`, `nmcli`, `bluetoothctl`, `pactl`, `brightnessctl`, `rfkill`, `xfce4-appfinder` | **PASS** | Struts, previews, network, BT, audio, brightness, radios, launcher |
| `wmctrl` | **WARNING** | Workspace fallback (`sudo apt install wmctrl`) |
| `playerctl` | **WARNING** | MPRIS2 CLI fallback (`sudo apt install playerctl`) |
| `plank` | **WARNING** | Optional legacy dock mode (`Liquid Dock` is default) |
| `touchegg` | **WARNING** | Optional alt gesture daemon (`evdev` is default) |

*Note: External media players (`vlc`, `mpv`, `spotify`) are optional and not installed.*
