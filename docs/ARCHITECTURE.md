# Architecture Overview

KaliOS Sonoma Edition is organized into decoupled Python/GTK 3.0 + Cairo components that communicate over user-private (`0600`) Unix domain sockets inside `$XDG_RUNTIME_DIR/kalios-sonoma/`.

## Directory Layout

```
KaliOS-Sonoma/
├── core/            # System detection, config validation, PID/IPC, trio panel sync, theme/wallpaper watcher
├── dynamic_island/  # Top-center floating glass pill + system/net/bat/bt/audio/media monitors + animations
├── control_center/  # Top-right Status Pill + frosted 2-column Quick Settings dashboard & controllers
├── dock/            # Standalone Liquid Glass floating dock (+ legacy Plank config fallback)
├── task_view/       # Full-screen glassmorphic window overview + non-blocking async PreviewCache
├── gestures/        # Pure-Python evdev 3-finger swipe daemon + Touchégg/libinput config generators
├── cursor_scaler/   # Click-through Cairo shake-to-magnify cursor overlay
├── top_bar/         # Optional translucent top menu bar (disabled by default)
├── settings_app/    # 9-tab dark GTK 3 Settings GUI
├── compositor/      # Picom v13 rules generator, performance profiles, XRender fallback, CLI
├── integration/     # XFCE shortcuts, Airplane Mode, D-Bus, autostart helpers
├── themes/          # GTK CSS, SVG emblem, XFWM4 helper, procedural wallpaper generator
├── config/          # default_config.json (authoritative defaults) & synced settings.json template
├── scripts/         # start/stop/restart, process/compositor/gesture audits, diagnostics, repair, rollback
├── tests/           # Automated unit/integration tests + headless visual harness
├── docs/            # Architecture, configuration, install, customization, troubleshooting
└── reports/phase1/  # Phase 1 audit, test, optimization, and closure reports
```

## Runtime Topology & IPC

- **Core always-on daemons (6):** `picom`, `dynamic_island`, `liquid_dock`, `status_pill`, `cursor_scaler`, `evdev_daemon`.
- **On-demand overlays (2):** `task_view` and `control_center` (exit automatically after `system.overlay_idle_exit_s` seconds hidden when `preload_overlays = false`).
- **Synchronized Trio Reveal:** `core/panel_sync.py` broadcasts `sync_show`/`sync_hide` across `dynamic_island.sock`, `status_pill.sock`, and `liquid_dock.sock`.
- **Non-blocking UI Threading:** Slow probes (`nmcli`, `bluetoothctl`, `wpctl`, `MPRIS2`, `import` window captures) run on worker threads and dispatch UI updates via `GLib.idle_add`. Dynamic Island IPC transitions use `GLib.PRIORITY_DEFAULT` + monotonic `_transition_gen` tokens so newer commands cancel stale animations immediately.

## Compositor & Security Posture

- Single active compositor: Picom `v13` (`glx`, `vsync = true`, `use-damage = true`, `unredir-if-possible = true`, global `blur-background = false`, scoped `dual_kawase` blur strictly on KaliOS glass windows). XFWM4 compositing is disabled when Picom runs and auto-restored on Picom failure.
- No root UI execution (`start.sh` refuses `id -u == 0`).
- Unix sockets use mode `0600` inside `$XDG_RUNTIME_DIR/kalios-sonoma/`.
- Wi-Fi passwords are never read, logged, or displayed.
- Legacy `xfce4-panel` is retired via `xfce4-panel --quit` when `dock.disable_xfce_panel = true`, with full backup preserved for rollback.

## Future Refactoring Plan (Technical Debt — Phase 2)

- Split `dynamic_island/ui.py` (~1,900 LOC) into `island_header.py`, `tabs/{overview,system,network,media}.py`, and `island_controller.py`.
- Split `control_center/main.py` (~1,090 LOC) into `cc_cards.py`, `cc_drawers.py`, and `cc_controller.py`.
- Split `dock/liquid_dock.py` (~938 LOC) into `dock_items.py` and `dock_renderer.py`.
