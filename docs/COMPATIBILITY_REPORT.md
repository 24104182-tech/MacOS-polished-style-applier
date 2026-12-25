# Phase 1: System Inspection & Compatibility Report

Inspected on **2026-12-24** on target host (`Kali GNU/Linux Rolling 2026.4`).

## Hardware & Session Summary

| Component | Detected Value | Compatibility Status |
|---|---|---|
| OS | Kali GNU/Linux Rolling 2026.4 (`kali-rolling`) | Supported |
| Kernel | `7.2.15+kali-amd64` (`x86_64`) | Supported |
| Desktop Environment | XFCE 4.20 (`xfce4-panel 4.20.8-2`, `xfwm4 4.20.0-1`, `xfce4-session 4.20.4-1`, `xfdesktop4 4.20.2-2`) | Supported |
| Session Type | `x11` (`lightdm-xsession`) | Supported |
| CPU / RAM | 4 logical cores, 7.5 GiB RAM (7.7 GiB swap) | Good headroom |
| GPU | Intel Iris Plus Graphics G1 (Ice Lake, rev 07) | GLX + `dual_kawase` blur supported |
| Power Supply | `BAT0` + `AC` detected via `/sys/class/power_supply/` | Battery + charging supported (`current_now` absent; `upower` fallback handled) |
| Thermal Zones | `thermal_zone4` (`x86_pkg_temp`), `thermal_zone0` (`acpitz`), `thermal_zone3` (`B0D4`) | CPU temp supported |
| Display / D-Bus (inspection env) | `$DISPLAY` unset in sandbox container; `Xvfb` (`2:21.1.26-1`) available | Headless X11 rendering tests verified via `Xvfb` |

## Software Stack

| Tool / Library | Status | Notes |
|---|---|---|
| Python | `3.14.10` | Supported |
| GTK 3.0 GI (`gir1.2-gtk-3.0`) | `3.24.52-3` | **Selected UI Toolkit** |
| GTK 4.0 GI (`gir1.2-gtk-4.0`) | Missing (`libgtk-4-1` present, GI typelib missing) | Not used |
| `gir1.2-wnck-3.0` | `43.3-1+b2` | Used for active app title in Top Bar |
| `gir1.2-notify-0.7` | `0.8.9-1` | Available |
| `python3-cairo` | `1.29.2-1` | Used for crisp glassmorphism rendering |
| `python3-psutil` | `7.2.2-3` | Used for CPU, RAM, disk, network monitoring |
| `python3-dbus` | `1.5.1-2` | Used for MPRIS2 & UPower D-Bus integration |
| `python3-pil` | `13.0.0-1+b1` | Used for wallpaper generator & artwork scaling |
| Picom | `v13` (`13-1+b1`) | Supports `glx`/`xrender`/`egl`, `dual_kawase`, `corner-radius`, `rules`, `animations` |
| `fonts-inter` | `4.1+ds1-4` | Pre-installed (`Inter`, `Inter Display`) |
| `nmcli` / `pactl` / `wpctl` / `upower` / `gdbus` / `sensors` | All installed | Full monitor & control support |
| `xdotool` / `xrandr` / `xprop` / `xwininfo` | All installed | Display & window inspection ready |
| `plank` | **Not installed** | `install.sh` offers optional `sudo apt install plank` |
| `playerctl` | Not installed | Direct MPRIS2 via `python3-dbus` + `gdbus` fallback (no dependency required) |
| `wmctrl` / `rofi` | Not installed | Optional; not required |
| `WhiteSur-gtk-theme` / `WhiteSur-icon-theme` | Not installed | `install.sh` clones, pauses for inspection, and installs dark variants on confirmation; falls back cleanly to `Kali-Dark` + `Flat-Remix-Blue-Dark` |
| `imagemagick` / `xvfb` / `x11-apps` | Installed | Used for visual test suite & screenshot verification |

## Architecture Decisions Based on Inspection

1. **GTK 3.0 + Cairo** instead of GTK 4.0 because `gir1.2-gtk-4.0` is absent while `gir1.2-gtk-3.0` (`3.24.52`), `wnck-3.0`, and `pycairo` are natively installed and give full X11 RGBA transparency, `keep_above`, `skip_taskbar_hint`, `stick`, and multi-monitor `Gdk.Display` control.
2. **Picom v13 modern `rules = ({ ... })` syntax** instead of deprecated `shadow-exclude` / `blur-background-exclude` / `corner-radius-rules`, with an automatic `xrender` fallback config (`compositor/picom-xrender.conf`) if GLX or virtualized graphics fail.
3. **Graceful fallbacks everywhere**:
   - Missing `BAT0/current_now` → `upower` fallback for remaining time, clean "Calculating" / hidden ETA.
   - Desktops with no battery → hides or shows AC/Desktop badge.
   - Missing `plank` → warns cleanly and lets user install via `install.sh` without crashing.
   - Missing `WhiteSur` → seamlessly falls back to pre-installed `Kali-Dark` + `Flat-Remix-Blue-Dark`.
   - Missing `$DISPLAY` or compositor → detects cleanly and logs actionable errors.
   - No `playerctl` → direct MPRIS2 D-Bus (`org.mpris.MediaPlayer2.*`) with `gdbus` fallback.
4. **Pre-installed `Inter` 4.1 typography** — zero external font downloads required.
5. **Custom procedurally generated Sonoma-inspired wallpaper** (`themes/wallpapers/generate_wallpaper.py`) — works completely offline on first install.
