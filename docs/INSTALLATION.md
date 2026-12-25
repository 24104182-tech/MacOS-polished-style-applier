# Installation Guide

## Prerequisites

Target OS: **Kali Linux Rolling with XFCE 4.20 (X11)** and **Python 3.11+**.

Most dependencies are pre-installed on Kali Linux. Optional packages that `install.sh` checks and offers to install via `sudo apt`:

- `plank` — bottom macOS-style dock
- `picom` — compositor (v13 supported natively)
- `fonts-inter` — Inter UI typography
- `xdotool`, `x11-xserver-utils`, `lm-sensors`
- `python3-gi`, `gir1.2-gtk-3.0`, `python3-cairo`, `python3-psutil`, `python3-dbus`, `python3-pil`

## Safe Installation Steps

1. Make sure you are logged into your **regular user** XFCE desktop session (do **not** run as `root`).
2. Run the interactive installer:
   ```bash
   chmod +x install.sh uninstall.sh update.sh scripts/*.sh
   ./install.sh
   ```
3. Review the system detection summary and confirm when prompted.
4. `install.sh` will:
   - Back up your existing XFCE theme/font/window layout, Picom config, and Plank config into `~/.local/share/kalios-sonoma/backups/`.
   - Offer to install any missing `apt` packages.
   - Optionally clone `WhiteSur-gtk-theme` and `WhiteSur-icon-theme` into `~/.local/share/kalios-sonoma/src/` so you can inspect them before installing user-level dark variants.
   - Generate your validated config at `~/.config/kalios-sonoma/settings.json` and a Sonoma dark aurora wallpaper at `~/.local/share/kalios-sonoma/wallpapers/kalios-sonoma-dark.png`.
   - Generate a Picom v13-compatible config at `~/.config/kalios-sonoma/picom.conf`.
   - Configure Plank dock theme (`KaliOS-Sonoma`) and launcher shortcuts.
   - Add user-level autostart (`~/.config/autostart/kalios-sonoma.desktop`).
   - Launch KaliOS if `$DISPLAY` is active.

## Running Without WhiteSur or Plank

If you skip WhiteSur or Plank installation, KaliOS falls back cleanly:
- GTK theme → `Kali-Dark` (or `Adwaita-dark`)
- Icons → `Flat-Remix-Blue-Dark`
- Dynamic Island, Settings, Top Bar, wallpaper, and Picom all work independently.

## Uninstalling

```bash
./uninstall.sh
```

This interactively stops KaliOS, removes autostart, restores your backed-up XFCE/Picom/Plank configuration, and preserves personal files and Kali packages.
