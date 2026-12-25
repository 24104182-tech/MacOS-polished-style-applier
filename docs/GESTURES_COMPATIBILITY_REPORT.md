# Phase 1: Gestures, Task View & Control Center Compatibility Report

Inspected live on **2026-12-24** (`Kali GNU/Linux Rolling 2026.4`, `x11` `:0.0`, `1366×768` `eDP-1`).

## Hardware & Capability Matrix

| Component | Detected Value | Status & Strategy |
|---|---|---|
| Display Server | `x11` (`:0.0`), XFCE `4.20.8`, Picom `v13` | Supported |
| Touchpad Device | `ELAN0703:01 04F3:30A0 Touchpad` (`/dev/input/event5`, `EV=1b`, `ABS=2e0800000000003`) | **Multitouch hardware supported** |
| Touchpad Permissions | `/dev/input/event5` is `root:input`; user `vimal` not in `input` group | Direct `evdev` needs `input` group; Touchégg daemon (runs as root service) recommended |
| Gesture Daemons | `touchegg`: missing, `libinput-gestures`: missing, `libinput`: missing, `python3-evdev`: missing | Config templates + modular engine built; keyboard shortcut triggers work immediately without root |
| Window Management | `wmctrl`: missing, `xdotool`: installed, **`Wnck 3.0`**: installed | Full native X11 window/workspace control via `Wnck` (no `wmctrl` required) |
| Virtual Desktops | `4` workspaces (`1`, `2`, `3`, `4`) | Supported natively via `Wnck` |
| Wi-Fi & Airplane | `nmcli` + `rfkill` installed | Full toggle, scan, connect, disconnect (passwords never logged) |
| Bluetooth | `bluetoothctl` installed (`Powered: yes`) | Full power toggle, paired list, scan, connect/disconnect |
| Audio | `wpctl` (PipeWire) + `pactl` (PulseAudio) | Full volume, mute, output & input selection |
| Backlight | `/sys/class/backlight/intel_backlight` (`max=19200`, read-only); `brightnessctl`: missing | Reads live hardware %; uses safe `xrandr --output eDP-1 --brightness` fallback immediately |
| Night Light | `redshift`/`gammastep`/`sct`: missing; **`xgamma`**: installed | Live warm color temperature toggle via `xgamma` immediately |
| Battery | `BAT0` + `upower` installed | Full percentage, charging status, ETA |
| Notifications | `xfce4-notifyd` running (PID `1300`) | Integrated cleanly without duplicating notification daemon |

## Recommendations to Enable Hardware 3-Finger Touchpad Swipes

To activate live physical 3-finger touchpad swipes (in addition to the working keyboard shortcuts):

- **Recommended (most secure, no `input` group needed):**
  ```bash
  sudo apt install touchegg && sudo systemctl enable --now touchegg
  ```
  Then KaliOS automatically uses `~/.config/touchegg/touchegg.conf`.
- **Optional hardware backlight control:**
  ```bash
  sudo apt install brightnessctl
  ```
