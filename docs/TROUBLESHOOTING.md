# Troubleshooting & Recovery

## Emergency Rollback (Desktop Won't Start / Compositor Issue)

Run from a terminal or TTY (`Ctrl+Alt+F3`):

```bash
bash /path/to/KaliOS-Sonoma/scripts/restore_backup.sh
```

This stops KaliOS & Picom, removes the autostart entry, restores XFCE's built-in compositor (`xfwm4 /general/use_compositing=true`), and restores your latest backed-up theme, Picom, and Plank settings.

## Common Issues

### 1. Dynamic Island shows solid black instead of translucent glass
- Confirm Picom (or XFCE compositing) is running: `./scripts/diagnostics.sh`
- Check logs: `~/.cache/kalios-sonoma/run/dynamic_island.log`
- Switch Picom backend from `glx` to `xrender` in Settings → Effects & Picom if running inside VirtualBox/VMware.

### 2. Picom fails to start or screen flickers in a VM
- Run Picom with the safe fallback config:
  ```bash
  picom --config compositor/picom-xrender.conf -b
  ```
- KaliOS's `safe_start_picom()` automatically tries XRender fallback and restores XFWM4 compositing if both fail.

### 3. Plank dock doesn't appear
- `plank` may not be installed: `sudo apt install plank`
- Verify `dock.enabled` is `true` in Settings.

### 4. No media controls shown
- Media controls appear automatically when an MPRIS2-compatible player (Spotify, VLC, Firefox, MPV, Rhythmbox) is open. No `playerctl` is required — KaliOS uses D-Bus directly.

### 5. Battery ETA says N/A
- Some laptops do not expose `current_now` / `power_now` via sysfs. Ensure `upower` is running (`sudo systemctl status upower`) or ignore if running on a desktop AC system.

### 6. Malformed `settings.json`
- KaliOS automatically backs up corrupt JSON to `settings.json.corrupt` and safely boots with defaults.

### 7. Inspect Logs & Diagnostics
```bash
./scripts/diagnostics.sh
tail -n 50 ~/.cache/kalios-sonoma/run/dynamic_island.log
```
