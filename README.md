# KaliOS — Sonoma Edition

A macOS Sonoma / Liquid Glass-inspired desktop customization suite for **Kali Linux XFCE** featuring a standalone floating **Dynamic Island**, **Top-Right Status Pill**, **Frosted Glass Control Center**, **Liquid Glass Dock**, **Task View**, **3-finger touchpad gestures**, **Shake Cursor**, **Picom v13** scoped glass blur, wallpaper-adaptive palette extraction, a **9-tab Settings GUI**, and full backup/recovery tooling.

> **Preserves Kali Linux completely:** Does not remove Kali tools, alter firewall/networking rules, or run any UI component as root.

## Core Components

- **Dynamic Island** (`dynamic_island/`): Frameless, always-on-top ARGB glass pill (top-center) with collapsed status (clock, date, BT, Wi-Fi, live audio `%`/mute, battery) and 4 expanded tabs (`Overview`, `System`, `Network`, `Media`), async coalesced PipeWire/PulseAudio volume slider, drag-to-move, notification pill, and generation-guarded transitions.
- **Top-Right Status Pill** (`control_center/status_pill.py`): Compact frosted glass pill displaying Wi-Fi, Bluetooth, Audio `%` (scroll-to-adjust), Battery `%`, Clock, Control Center toggle glyph, and Power glyph. Synchronized with Dynamic Island and Liquid Dock so hovering any one reveals all three together.
- **Control Center Dashboard** (`control_center/main.py`): Top-right 2-column frosted glass Quick Settings dashboard with warm amber (`#F5A14B`) symbolic toggles (`Wi-Fi`, `BT`, `Sound`, `DND`, `Night`, `Air`), async `Volume` & `Brightness` sliders, `Recent Apps`, `Media` (MPRIS2), `System & Clock`, `Power` actions (`Lock`, `Sleep`, `Restart`, `Power Off` via safe XFCE dialogs), and expandable `Wi-Fi / Bluetooth / Audio / Notifications` detail drawers.
- **Liquid Glass Dock** (`dock/liquid_dock.py`): Standalone GTK 3 + Cairo floating dock (`10px` above bottom edge) with cosine-wave hover zoom, `Wnck` active-app dots, true `autohide`, and automatic desktop launcher discovery (replaces legacy `xfce4-panel` while keeping backup).
- **Task View** (`task_view/`): Full-screen glassmorphic window & virtual desktop overview (`Super+Tab` / 3-finger swipe up) with non-blocking cached thumbnail refresh, search (`Ctrl+F`), arrow/Enter/Delete/Esc navigation, and move-to-desktop menu.
- **Three-Finger Gestures** (`gestures/evdev_daemon.py`): Lightweight pure-Python `evdev` daemon (`swipe down`: Show Desktop, `swipe up`: Task View, `swipe left/right`: Next/Prev Desktop) with XFCE keyboard shortcut fallbacks (`Super+Tab`, `Super+D`, `Super+A`, `Ctrl+Alt+Left/Right`).
- **Shake Cursor** (`cursor_scaler/shake_cursor.py`): Click-through CachyOS/macOS-style cursor scaler (`33Hz` throttled, hard-hide offscreen when idle).
- **Picom v13 Compositor** (`compositor/compatibility.py`): Scoped per-window `dual_kawase` blur strictly on KaliOS glass surfaces (`blur-background = false` globally). Three validated profiles (`performance`, `balanced`, `premium`) with live restart and CLI switcher.
- **On-Demand Overlay Memory Reclaim:** `task_view` and `control_center` launch on demand when `system.preload_overlays = false` and automatically exit after `system.overlay_idle_exit_s` (`180s` default) hidden.
- **KaliOS Settings App** (`settings_app/main.py`): Unified 9-tab dark GTK 3 settings window with JSON validation and live IPC reload.

## Quick Commands

```bash
./scripts/start.sh                                       # Start KaliOS stack safely
./scripts/stop.sh                                        # Stop KaliOS daemons cleanly
./scripts/restart.sh                                     # Restart KaliOS stack
./scripts/process_audit.sh                               # Check for duplicate/missing daemons
./scripts/compositor_check.sh                            # Verify Picom & XFWM4 compositor state
./scripts/gesture_check.sh                               # Verify touchpad & gesture daemon
python3 -m settings_app.main                             # Open Settings GUI
python3 -m compositor.compatibility --profile balanced   # Switch Picom profile (performance|balanced|premium)
./scripts/restore_backup.sh                              # Emergency rollback
python3 -m unittest discover -s tests -v                 # Run automated test suite
```

## Configuration

- **Defaults schema:** `config/default_config.json` (authoritative schema & defaults)
- **Active user config:** `~/.config/kalios-sonoma/settings.json` (overrides defaults via deep merge + clamping)
- **Picom configs:** `~/.config/kalios-sonoma/picom.conf` and `~/.config/picom/picom.conf`
- Full reference: [docs/CONFIGURATION.md](docs/CONFIGURATION.md)

## Documentation

- [Docs Index](docs/README.md)
- [Architecture Overview](docs/ARCHITECTURE.md)
- [Installation Guide](docs/INSTALLATION.md)
- [Configuration Reference](docs/CONFIGURATION.md)
- [Backup Procedures](docs/BACKUP.md)
- [Recovery & Restore Guide](docs/RESTORE.md)
- [Troubleshooting Handbook](docs/TROUBLESHOOTING.md)
- [Developer Guide](docs/DEVELOPMENT.md)
- [Changelog](docs/CHANGELOG.md)
- [Known Issues & Limitations](docs/KNOWN_ISSUES.md)
- [Phase 5 Closure Report](reports/phase5/PHASE5_CLOSURE_REPORT.md)

## License

MIT — see [LICENSE](LICENSE).
