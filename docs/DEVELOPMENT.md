# Developer Guide

## 1. Repository Layout

```
KaliOS-Sonoma/
├── core/            # Shared config, PID/IPC, spawn_detached, panel_sync, theme/wallpaper watchers
├── dynamic_island/  # Top-center Dynamic Island (GTK 3 + Cairo) + telemetry monitors + animations
├── control_center/  # Top-right Status Pill + 2-column frosted Control Center dashboard & controllers
├── dock/            # Standalone Liquid Glass Dock (+ legacy Plank manager fallback)
├── task_view/       # Full-screen window & workspace overview + async PreviewCache
├── gestures/        # Pure-Python evdev 3-finger daemon + Touchégg/libinput config generators
├── cursor_scaler/   # Click-through Cairo shake-to-magnify cursor overlay
├── top_bar/         # Optional translucent menu bar (disabled by default)
├── settings_app/    # 9-tab dark GTK 3 Settings GUI
├── compositor/      # Picom v13 generator, profiles, XRender fallback, CLI
├── integration/     # XFCE shortcuts, Airplane Mode, D-Bus, autostart helpers
├── themes/          # GTK CSS overrides, SVG emblem, XFWM4 script, wallpaper generator
├── config/          # default_config.json (authoritative defaults) & synced settings.json
├── scripts/         # Lifecycle, backup, restore, audit, diagnostics, repair scripts
├── tests/           # 22 unit/integration tests + headless visual harness
├── docs/            # Complete technical documentation suite
└── reports/         # Phase 1, Phase 2 gap, and Phase 4 QA reports
```

## 2. Engineering Conventions

- **Never run UI as root.** Refuse `id -u == 0` in launchers.
- **No `shell=True`, `os.system()`, `eval()`, or `exec()`.** Always pass argument lists.
- **Use `core.process_manager.spawn_detached()`** for launching apps/scripts from long-lived daemons so finished children are reaped (prevents zombies).
- **Never mutate GTK widgets from worker threads.** Marshal updates through `GLib.idle_add`.
- **Generation tokens for async UI:** Follow `_transition_gen` (`dynamic_island/ui.py`) and `_refresh_gen` (`task_view/overview.py`) to ignore stale callbacks during rapid interaction.
- **Never touch `settings.json` without validation/backup.** Add new keys to `config/default_config.json` and bounds to `CONSTRAINTS` in `core/config_manager.py`.
- **Keep IPC sockets mode `0600`** inside `$XDG_RUNTIME_DIR/kalios-sonoma/`.

## 3. Safe Modification Workflow

1. Create a backup (`./scripts/backup.sh`).
2. Create or work on a Git branch (baseline on `main`).
3. Make small, isolated edits; avoid bundling refactors with bug fixes.
4. Compile-check and run the full test suite:
   ```bash
   python3 -m py_compile <modified_files.py>
   python3 -m unittest discover -s tests -v
   ```
5. Restart affected daemons (`./scripts/restart.sh`) and verify:
   ```bash
   ./scripts/process_audit.sh
   ./scripts/compositor_check.sh
   ps -eo pid,ppid,stat,comm | awk '$3 ~ /Z/'
   ```
6. Update docs if behavior, config keys, or commands changed.

## 4. Planned Technical Debt Refactors (Future Phase)

- Decompose `dynamic_island/ui.py` (`1,912` LOC), `control_center/main.py` (`1,101` LOC), and `dock/liquid_dock.py` (`938` LOC) into focused submodules.
- Narrow the `56` broad `except Exception:` blocks to specific exception types with structured debug logging.
- Keep `config/default_config.json` as the single schema source when adding future features.
