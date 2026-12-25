# Phase 1 — Picom & XFCE Compositor Audit

**Captured:** 2026-12-25 +05:30  
**Overall Status:** **VERIFIED** (no compositor conflict)

## Active Compositor State
- **XFWM4 built-in compositing (`/general/use_compositing`):** `false`
- **Running `picom` instances:** `1` (`PID 1383`, parent `xfce4-session` `PID 1140`, started via `/etc/xdg/autostart/picom.desktop`)
- **Competing compositors (`compton`, `xcompmgr`, `mutter`, `kwin`):** `none`
- **Picom version:** `v13`
- **Config parity:** `~/.config/picom/picom.conf` and `~/.config/kalios-sonoma/picom.conf` are **byte-for-byte identical** (`diff -u` empty).

## Active Configuration (`profile=balanced`)
- `backend = "glx"`, `vsync = true`, `use-damage = true`, `unredir-if-possible = true`
- `shadow = true`, `shadow-radius = 12`, `shadow-opacity = 0.36`, `crop-shadow-to-monitor = true`
- `fading = true`, `fade-in-step = 0.06`, `fade-out-step = 0.06`, `fade-delta = 8`, `no-fading-destroyed-argb = true`
- `corner-radius = 12` (disabled on `desktop`, maximized, fullscreen, docks, cursor overlay, and KaliOS glass windows that render Cairo corners)
- **Blur optimization:** `blur-background = false` **globally**, enabled ONLY via Picom v13 `rules:` for `kalios-dynamic-island`, `kalios-top-bar`, `kalios-liquid-dock`, `kalios-task-view`, `kalios-control-center`, and `kalios-status-pill` (`dual_kawase`, `blur-strength = 4`).
- `XRender` fallback exists at `compositor/picom-xrender.conf`.

## Resource Footprint
- `picom` RSS: `87.6 MB` (`89,696 KB`), CPU: `2.7%–2.8%` (active desktop with IDE).

## Performance Profiles
- `performance`, `balanced`, and `premium` profiles are implemented in `compositor/compatibility.py` with live restart via Settings GUI and CLI (`python3 -m compositor.compatibility --profile ...`).
- Previously live-tested on 2026-12-24 (`performance` / `premium` / `balanced` restarted cleanly with expected config values).

## Verification Notes
| Check | Status | Notes |
| :--- | :---: | :--- |
| Single active compositor | **VERIFIED** | `xfwm4 use_compositing=false`, 1× `picom v13` |
| Picom v13 `rules:` syntax | **VERIFIED** | No legacy options, clean startup |
| Scoped blur (no global lag) | **VERIFIED** | `blur-background = false` globally |
| Dynamic Island / Dock / Pill transparency | **VERIFIED** | Live ARGB visual + screenshots |
| Window open/close/drag/video/browser tearing | **NOT TESTED** (automated) | Requires subjective visual sign-off |
| Plank transparency | **N/A** | `plank` is not installed (`liquid_dock.py` used instead) |
