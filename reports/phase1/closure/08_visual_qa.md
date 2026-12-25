# Phase 1 Closure — 08 Visual & Interaction QA (`1366×768`)

**Date:** 2026-12-25 +05:30

## Objective Geometry & Overlap Verification (`xwininfo -root -tree`)
| Window | Class | Geometry | Overlap Check |
| :--- | :--- | :--- | :---: |
| `KaliOS Dynamic Island` | `kalios-dynamic-island` | `696×456+335+0` (expanded) / `464×86+451+0` (collapsed) | Clear of Status Pill (`996`) when collapsed |
| `KaliOS Status Pill` | `kalios-status-pill` | `368×50+996+0` | Top-right corner, clear of right-side buttons when tucked |
| `KaliOS Liquid Dock` | `kalios-liquid-dock` | `944×118+211+658` | Centered bottom, floating `10px` above `768px` edge |
| `KaliOS Control Center` | `kalios-control-center` | `680×551+672+50` | Fits cleanly inside `1366×768` (`50+551=601 < 768`) |
| `KaliOS Task View` | `kalios-task-view` | `1366×768+0+0` | Full-screen primary monitor |
| `xfce4-panel` (legacy) | — | **Absent (`0` instances)** | No bottom panel collision |

## Component Visual & Interaction Checklist
| Component | Objective Automated Check | Visual Observation (From Live Screenshots) |
| :--- | :--- | :--- |
| **Dynamic Island** | 5× `150ms` repro converged `21–22ms`, 50× rapid cycles `0` IPC fails | Crisp ARGB pill, wallpaper-matched tint/rim, live `%` audio readout |
| **Status Pill** | Trio `sync_show`/`sync_hide` `3/3 OK`, `0` errors | Crisp top-right pill (`Wi-Fi`, `BT`, `Audio %`, `Battery %`, `Clock`, `CC`, `Power`) |
| **Liquid Glass Dock** | `autohide` enabled, tucked bar inside `y=762`, `0` errors | No legacy Panel 1 behind dock; clean icons & hover magnification |
| **Task View** | `3/3` cold/repeat opens `visible=True` at `+251–253ms`, cached previews ready | `NOT TESTED` multi-monitor (`1` active display only) |
| **Control Center** | Fits `1366×768`, 2-column layout, symbolic icons verified (`cc_final.png`) | Warm amber toggles & thick pill sliders clean, bottom cards aligned |
| **Picom Effects** | `glx`, `vsync=true`, global blur `false`, scoped blur on 6 KaliOS classes | Browser scrolling & video tearing: **NOT TESTED** (manual subjective check) |
| **Multi-Monitor** | `HDMI-1`, `DP-1..4` disconnected | **NOT TESTED** (single `eDP-1` monitor available) |
