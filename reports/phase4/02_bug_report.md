# Closure Phase 4 — Bug Tracking Report

**Date:** 2026-12-25 +05:30  
**Backup Before Fixes:** `/home/vimal/.local/share/kalios-sonoma/backups/phase4_20261225_192338`

| Bug ID | Component | Severity | Root Cause | Fix Applied | Verification | Status |
| :--- | :--- | :---: | :--- | :--- | :--- | :---: |
| **`BUG-P4-01`** | GTK 3.0 / 4.0 theming | **HIGH** | `~/.config/gtk-3.0/settings.ini` (`Breeze`, `Flat-Remix-Blue-Dark`, `Windows-10-Icons`, `Noto Sans`) and `gtk-4.0/settings.ini` drifted from `xsettings`/`gsettings` (`WhiteSur-Dark-blue`, `WhiteSur-dark`, `WhiteSur-cursors`, `Inter 10`) | Added `sync_gtk_settings_ini()` in `core/theme_manager.py`, wired into `apply_appearance()`, synced both files live | Read-back of both `settings.ini` files matches `xsettings`/`gsettings` | **RESOLVED & VERIFIED** |
| **`BUG-P4-02`** | `liquid_dock`, `dynamic_island`, `control_center`, `status_pill`, `settings_app` | **MEDIUM** | Un-reaped `subprocess.Popen` calls left `<defunct>` zombies (`30567 thunar <defunct>` under `liquid_dock`) | Added `spawn_detached()` in `core/process_manager.py` (daemon `proc.wait()` reaper, no `shell=True`) and updated all 5 UI modules | `test_spawn_detached_and_launcher_fallback` PASSED; post-restart `0` zombies | **RESOLVED & VERIFIED** |
| **`BUG-P4-03`** | App Launcher (`Launchpad`, `All apps`) | **MEDIUM** | Called `xfce4-popup-whiskermenu` unconditionally even when `xfce4-panel` is retired | Added `resolve_app_launcher_cmd()` falling back to `/usr/bin/xfce4-appfinder` when `xfce4-panel` is absent | Returned `['xfce4-appfinder']` live; unit test PASSED | **RESOLVED & VERIFIED** |
| **`BUG-P4-04`** | XFCE / XFWM4 keyboard shortcuts | **MEDIUM** | `/xfwm4/custom` kept duplicate bindings for `<Super>Tab`, `<Super>d`, `<Primary><Alt>Left`, `<Primary><Alt>Right` colliding with `/commands/custom` | Backed up `xfce4-keyboard-shortcuts`, cleared the 4 colliding `/xfwm4/custom` entries (preserved `<Alt>Tab` and all other bindings) | `xfconf-query` verified `0` collisions | **RESOLVED & VERIFIED** |
| **`BUG-P4-05`** | Qt5 / Qt6 (`qt5ct`, `qt6ct`) | **LOW** | `icon_theme=Flat-Remix-Blue-Dark` & `Cantarell` font (predates KaliOS) | Documented; deferred to keep changes minimal | `cat ~/.config/qt5ct/qt5ct.conf` | **OPEN (LOW)** |
| **`BUG-P4-06`** | `xfwm4 /general/workspace_names` & duplicate `fix-old-genmon-config.desktop` | **LOW** | 10 names for 4 workspaces; stock Kali desktop file in both autostart dirs | Documented; harmless | `xfconf-query` / `ls` | **OPEN (LOW)** |
