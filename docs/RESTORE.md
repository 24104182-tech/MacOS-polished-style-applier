# Recovery & Restoration Procedures

> **Safety rule:** Always create a fresh backup before restoring over live files:
> `./scripts/backup.sh`

## 1. Emergency Full Recovery (From XFCE or TTY)

Stops KaliOS & Picom, removes autostart to stop restart loops, re-enables XFWM4 built-in compositing, and restores the latest XFCE/Picom backups:

```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
./scripts/restore_backup.sh
xfce4-panel -r &
```

## 2. Targeted Component Recovery

### A. Broken or Missing Liquid Glass Dock
```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
./scripts/start.sh
# Inspect errors if it fails to launch:
cat /run/user/1000/kalios-sonoma/liquid_dock.log
```
To restore the original XFCE Panel 1 instead:
1. Set `"disable_xfce_panel": false` in `~/.config/kalios-sonoma/settings.json`.
2. Start `xfce4-panel &`.
3. Optionally restore `panel1_clear_20261224_193049/xfce4-panel.xml` into `~/.config/xfce4/xfconf/xfce-perchannel-xml/`.

### B. Missing Top Panel (Dynamic Island) or Status Pill
```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
./scripts/start.sh
./scripts/process_audit.sh
cat /run/user/1000/kalios-sonoma/dynamic_island.log /run/user/1000/kalios-sonoma/status_pill.log
```

### C. Compositor (Picom) Crash, Flickering, or Black Screen
```bash
# Immediate fallback to XFCE built-in compositor:
pkill -TERM -x picom || true
xfconf-query -c xfwm4 -p /general/use_compositing -s true

# Or switch to lowest-cost Picom profile:
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
python3 -m compositor.compatibility --profile performance
./scripts/compositor_check.sh
```

### D. Gesture Service Failure
```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
./scripts/gesture_check.sh
cat /run/user/1000/kalios-sonoma/gesture_daemon.log
./scripts/restart.sh
```
If `readable=false`, add your user to `input` (`sudo usermod -aG input "$USER"`) and re-login once. Keyboard shortcuts (`Super+Tab`, `Super+D`, `Super+A`, `Ctrl+Alt+Left/Right`) always work as fallback.

### E. Theme or GTK 3/4 Corruption
```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
python3 -c "from core.theme_manager import sync_gtk_settings_ini; sync_gtk_settings_ini('WhiteSur-Dark-blue', 'WhiteSur-dark', 'Inter', 10, 'WhiteSur-cursors', 'icon,menu:minimize,maximize,close')"
# Or restore pre-Phase-4 ini backups:
cp -a ~/.local/share/kalios-sonoma/backups/phase4_20261225_192338/gtk3_settings.ini ~/.config/gtk-3.0/settings.ini
cp -a ~/.local/share/kalios-sonoma/backups/phase4_20261225_192338/gtk4_settings.ini ~/.config/gtk-4.0/settings.ini
```

### F. Broken Keyboard Shortcuts
Inspect the pre-Phase-4 snapshot at `~/.local/share/kalios-sonoma/backups/phase4_20261225_192338/xfce4-keyboard-shortcuts.txt` and restore individual keys with `xfconf-query -c xfce4-keyboard-shortcuts -p "<prop>" -s "<value>" -n -t string`.

### G. Startup Configuration Error / Login Loop
```bash
rm -f ~/.config/autostart/kalios-sonoma.desktop
xfconf-query -c xfwm4 -p /general/use_compositing -s true
```

## 3. Restoring From a Verified Backup Archive (Tested Method)

Extract first into a temporary directory — **never extract directly over `$HOME`**:

```bash
cd ~/.local/share/kalios-sonoma/backups
sha256sum -c kalios_backup_20261225_192848.tar.gz.sha256
TMP="$(mktemp -d)"
tar -xzf kalios_backup_20261225_192848.tar.gz -C "$TMP"
# Review and copy back only the files you need:
cp -a "$TMP"/snapshot_*/configs/kalios-sonoma/settings.json ~/.config/kalios-sonoma/settings.json
rm -rf "$TMP"
```

*Tested on 2026-12-25: `kalios_backup_20261225_192848.tar.gz` verified via SHA-256, extracted to `/tmp`, and `settings.json` matched live file byte-for-byte.*

See also: [BACKUP.md](BACKUP.md), [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
