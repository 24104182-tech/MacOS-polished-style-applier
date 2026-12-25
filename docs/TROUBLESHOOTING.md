# Troubleshooting Handbook

## 1. Panels Stay Hidden or Won't Reveal Together
- **Beginner:** Move the mouse all the way to the top-center, top-right, or bottom-center edge. All three bars reveal together.
- **Cause:** A daemon stopped, or a peer exited without sending `sync_hide`.
- **Diagnose:** `./scripts/process_audit.sh`
- **Fix:** `./scripts/restart.sh` (verify all 6 core daemons report `[OK]`).

## 2. "Another composite manager is already running"
- **Cause:** Both XFWM4 built-in compositing and Picom are active.
- **Diagnose:** `./scripts/compositor_check.sh`
- **Fix:**
  ```bash
  xfconf-query -c xfwm4 -p /general/use_compositing -s false
  python3 -m compositor.compatibility --profile balanced
  ```
- **Rollback:** `pkill -TERM -x picom; xfconf-query -c xfwm4 -p /general/use_compositing -s true`

## 3. High CPU / Sluggish Glass Effects
- **Cause:** `premium` profile blur strength (`7`) on low-power integrated GPU.
- **Fix:** Switch to `performance` or `balanced`:
  ```bash
  python3 -m compositor.compatibility --profile performance
  ```

## 4. Three-Finger Swipe Gestures Not Firing
- **Diagnose:** `./scripts/gesture_check.sh`
- **Common causes:**
  - `readable: false` → Run `sudo usermod -aG input "$USER"` and log out/in once.
  - `evdev_daemon` not running → `./scripts/start.sh`.
  - Check live events: `tail -n 20 /run/user/1000/kalios-sonoma/gesture_daemon.log`.
- **Fallback:** Use `Super+Tab`, `Super+D`, `Super+A`, `Ctrl+Alt+Left/Right`.

## 5. App Launcher (`Launchpad` / `All apps`) Does Nothing
- **Cause:** Legacy `xfce4-panel` is retired so `xfce4-popup-whiskermenu` has no panel host.
- **Fix:** Already resolved in Phase 4 (`resolve_app_launcher_cmd()` launches `xfce4-appfinder`). Verify with:
  ```bash
  python3 -c "from core.process_manager import resolve_app_launcher_cmd; print(resolve_app_launcher_cmd())"
  ```

## 6. Malformed `~/.config/kalios-sonoma/settings.json`
- **Behavior:** `ConfigManager` automatically saves the broken file as `settings.json.corrupt` and boots with `config/default_config.json`.
- **Fix:** Inspect `settings.json.corrupt`, or restore from a verified backup per [RESTORE.md](RESTORE.md).

## 7. Control Center / Task View Uses Memory After Closing
- **Expected behavior:** In on-demand mode (`preload_overlays: false`), both stay warm for `180s` (`overlay_idle_exit_s`) for instant reopen, then exit cleanly to `0 KB`.
- **Verify:** `bash scripts/process_audit.sh` reports `[IDLE] task_view` / `[IDLE] control_center` after ~3.5 minutes hidden.

## 8. Wrong Theme / Icons in GTK Apps
- **Cause:** `~/.config/gtk-3.0/settings.ini` or `gtk-4.0/settings.ini` drifted from `xsettings`.
- **Fix:** Re-sync via `core.theme_manager.sync_gtk_settings_ini` (see [RESTORE.md](RESTORE.md#e-theme-or-gtk-34-corruption)).

## 9. Sound Slider / Volume Not Updating
- **Diagnose:** `wpctl get-volume @DEFAULT_AUDIO_SINK@` and `pactl get-sink-volume @DEFAULT_SINK@`.
- **Fix:** Ensure `pipewire`, `wireplumber`, and `pipewire-pulse` user services are active:
  `systemctl --user status pipewire wireplumber pipewire-pulse --no-pager`

## 10. Emergency Reset
Run `./scripts/restore_backup.sh` from a terminal or TTY to restore a clean stock XFCE session.
