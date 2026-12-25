# Phase 1 — Hardware, OS & System Audit

**Captured:** 2026-12-25 +05:30

## 1. Hardware & Operating System

| Item | Verified Value |
| :--- | :--- |
| **OS** | Kali GNU/Linux Rolling `2026.4` (`kali-rolling`) |
| **Kernel** | `Linux 7.2.15+kali-amd64 x86_64` |
| **CPU** | Intel Core i3-1005G1 @ 1.20 GHz (2 cores / 4 threads, `400–3400 MHz`) |
| **RAM** | `7.5 GiB` total, `7.7 GiB` swap (`0B` used) |
| **GPU** | Intel Iris Plus Graphics G1 (Ice Lake, `00:02.0`), kernel driver `i915`, Mesa `26.2.8-2` (`OpenGL 4.6 Core`, direct rendering `Yes`) |
| **Storage** | `SK hynix BC511 HFM256GDJTNI-82A0A` NVMe `238.5G`, `/` `226G` (`37G` used, `178G` free, `17%`) |
| **Display** | `X11` (`:0.0`), `eDP-1` `1366×768 @ 59.99 Hz` (single active monitor) |
| **XFCE** | `xfwm4 4.20.0`, `xfce4-panel 4.20.8` (retired cleanly, `0` running) |
| **Compositor** | Picom `v13` (launched by `/etc/xdg/autostart/picom.desktop`, parent `xfce4-session`) |
| **Python / GTK** | Python `3.14.10`, GTK `3.24.52` |
| **Fonts** | `Inter` & `Inter Display` installed (`/usr/share/fonts/opentype/inter/`) |
| **Dock** | Standalone `dock/liquid_dock.py` (`plank` **not installed**) |
| **Notification Daemon** | `xfce4-notifyd` (`PID 1385`) |
| **Audio** | PipeWire `1.6.12` + WirePlumber (`pipewire-pulse`, `wpctl`, `pactl`) |
| **Touchpad** | `ELAN0703:01 04F3:30A0 Touchpad` (`/dev/input/event5`, multitouch `True`, readable `True`) |

## 2. Startup Applications & User Services
- `~/.config/autostart/kalios-sonoma.desktop` → runs `scripts/start.sh` (`X-GNOME-Autostart-Delay=2`, `OnlyShowIn=XFCE`).
- `~/.config/autostart/fix-old-genmon-config.desktop` → Kali stock script.
- `/etc/xdg/autostart/picom.desktop` → launches `picom` (reads `~/.config/picom/picom.conf`, identical to `~/.config/kalios-sonoma/picom.conf`).
- Active systemd user services are stock XFCE/PipeWire/D-Bus/GVFS/XDG portals + `drkonqi-coredump-cleanup.timer`. **No custom KaliOS systemd units or runaway timers.**

## 3. Journal Errors (Current Boot)
Only 2 unrelated non-KaliOS entries appeared:
- `pkexec[1811]`: Debian PAM `/usr/lib/pam.d` warning.
- `obexd[1878]`: `evolution-source-registry.service` not found (harmless BlueZ OBEX notice).

## 4. Backup Snapshot Taken for Phase 1
- Path: `/home/vimal/.local/share/kalios-sonoma/backups/phase1_20261225_185030`
- Contents: `autostart/`, `kalios-sonoma/`, `picom/`, `xfwm4.txt`, `xsettings.txt`.
- Prior backups preserved including `panel1_clear_20261224_193049/` and `pre_apply_*.json`.

## 5. Theme & GTK Audit
- Live GTK theme: `WhiteSur-Dark-blue` (XFWM4 theme: `Windows-10`).
- Live icon theme: `WhiteSur-dark` (`~/.config/kalios-sonoma/settings.json` drifted to `Adwaita` → **FIXED** to `WhiteSur-dark`).
- Window controls: right-side 3-button layout (`O|HMC` / `icon,menu:minimize,maximize,close`).
- Status: **VERIFIED** (with note that `plank` is intentionally replaced by `liquid_dock.py`).
