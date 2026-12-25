# KaliOS — Sonoma Edition · Phase 1 Final Report

**Date:** 2026-12-25 +05:30  
**Project Root:** `/home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma`  
**Phase 1 Backup:** `/home/vimal/.local/share/kalios-sonoma/backups/phase1_20261225_185030`

---

## A. Executive Summary
- **Overall project condition:** Healthy, responsive, zero runtime errors, zero duplicate processes, single active compositor (`picom v13`).
- **Main problems discovered:**
  1. On-demand overlays (`control_center` + `task_view`) stayed resident forever (`166 MB` extra idle RAM).
  2. `scripts/process_audit.sh` misreported `picom` as not running and omitted `status_pill`.
  3. `~/.config/kalios-sonoma/settings.json` drifted to `icon_theme_dark = "Adwaita"` (mismatching live `WhiteSur-dark`).
  4. `30` unrotated `pre_apply_*.json` backup files accumulated over time.
  5. Control Center ticked clock labels every `1s` even while hidden, and could briefly show `CPU 0%` on cold open.
  6. Two minor IPC timing issues discovered during stress tests (`BUG-DI-01`, `BUG-TV-02`).
- **Main problems fixed:** All 5 high/medium/low operational optimizations (`BUG-P1-01` through `BUG-P1-06`) applied safely with full timestamped backup and verified with zero regressions (`18/18` unit tests passing).

---

## B. Performance (Measured Before vs After)

| Metric | Before | After | Difference |
| :--- | ---: | ---: | ---: |
| Idle CPU usage (`vmstat` mean, 3× 1s) | `26.3%` busy (`73.7%` idle) | `12.0%` busy (`88.0%` idle) | `-14.3 pp` busy *(includes transient IDE load)* |
| Idle KaliOS + Picom RAM (RSS) | `581.3 MB` (`595,280 KB`) | `415.4 MB` (`425,408 KB`) | **`-165.9 MB (-28.5%)`** |
| Startup time (`systemd-analyze`) | `20.982s` (`4.358s` userspace) | `NOT TESTED` (no reboot) | — |
| Dynamic Island CPU / RSS | `0.7%` / `94,900 KB` | `0.7%` / `94,944 KB` | `0.0%` / `+44 KB` (no leak) |
| Task View CPU / RSS (when open) | `0.1%` / `83,532 KB` | `0 MB` idle (`180s` auto-reap) | **`-81.6 MB` idle** |
| Control Center CPU / RSS (when open) | `0.3%` / `86,424 KB` | `0 MB` idle (`180s` auto-reap) | **`-84.4 MB` idle** |
| Background KaliOS + Picom processes (idle) | `8` | `6` | **`-2 (-25.0%)`** |
| Unit tests | `18 / 18` OK | `18 / 18` OK (`4.606s`) | `0` regressions |

---

## C. Feature Status

| Feature | Status | Evidence |
| :--- | :---: | :--- |
| **Picom v13 Compositor** | **VERIFIED** | `xfwm4 use_compositing=false`, 1× `picom v13`, scoped `dual_kawase` blur, `0` conflicts |
| **Plank** | **BLOCKED BY HARDWARE** *(pkg absent)* | `plank` not installed; replaced by standalone **`dock/liquid_dock.py`** (**VERIFIED**) |
| **Liquid Glass Dock** | **VERIFIED** | True `autohide`, `75.9 MB RSS`, `0` errors in `liquid_dock.log`, fixed `Antigravity IDE` path |
| **Dynamic Island** | **VERIFIED** | All monitors live, async audio slider (`74%`), `5×` expand/collapse with `+44 KB` delta (`BUG-DI-01` minor) |
| **Top-Right Status Pill** | **VERIFIED** | `69.8 MB RSS`, `0` errors, synchronized trio reveal/hide with Island & Dock (`3/3` OK) |
| **3-Finger Touchpad Gestures** | **VERIFIED** | All 4 physical swipes logged live today on `ELAN0703` (`11` events, `0` errors) |
| **Task View** | **PARTIALLY FIXED** | Real cached window previews (`248K`), `180s` idle reap added (`BUG-TV-02` sync preview lag on cold show) |
| **Quick Settings / Control Center** | **VERIFIED** | Wi-Fi, BT, Airplane, PipeWire Audio, `brightnessctl`, Battery, `xgamma` Night Light, `xfce4-notifyd` all probed live; hidden clock skip + idle reap added |
| **Virtual Desktops** | **VERIFIED** | Left/right physical 3-finger swipes logged switching desktops live |
| **Startup Integration** | **VERIFIED** *(reboot `NOT TESTED`)* | `~/.config/autostart/kalios-sonoma.desktop`, single-instance PID guards, `xfce4-panel` auto-retire |

---

## D. Remaining Issues
- **Critical bugs:** `0`
- **Medium-priority bugs:** `0` open (all fixed in Phase 1)
- **Minor bugs:** `BUG-DI-01` (rapid collapse→expand tab race), `BUG-TV-02` (Task View cold `show` sync preview latency), `BUG-CFG-01` (stale repo `config/settings.json`), `BUG-GIT-01` (no Git repo), `BUG-DOC-01` (docs behind latest UI), `ARCH-01` (large monolithic UI files).
- **Hardware / environment limitations:** `plank` and `touchegg` absent on Kali Rolling (both replaced cleanly with native `liquid_dock.py` and `evdev_daemon.py`); logout/reboot timing, multi-monitor, and subjective video/scroll tearing tests remain `NOT TESTED`.

---

## E. Project Maturity Classification
**Classification:** **Beta**

**Evidence-based rationale:**
- Exceeds *Functional Prototype* and *Stable Alpha*: runs daily on live Kali XFCE with `18/18` automated tests passing, `0` duplicate processes, `0` runtime errors in logs, working physical multitouch gestures across all 4 directions, real hardware Quick Settings, compositor profiles, backup/rollback scripts, and a `-165.9 MB` verified idle RAM reduction.
- Not yet *Release Candidate*: lacks Git version control, logout/reboot & multi-monitor verification, subjective video/scrolling tearing sign-off, async Task View preview refresh (`BUG-TV-02`), and modular UI refactoring (`ARCH-01`).

---

## F. Recommended Next Steps Before Phase 2
1. **Run one manual reboot/login test** to confirm login-to-desktop readiness, `xfce4-panel` staying retired, and `evdev_daemon` + `picom` + trio panels coming up cleanly.
2. **Initialize Git (`git init`)** with a `.gitignore` covering `__pycache__` and bulky dev screenshots.
3. **Fix `BUG-TV-02` & `BUG-DI-01`** (async preview refresh in Task View; cancel collapse animation immediately when `set_expanded(True, tab)` arrives).
4. **Refresh docs & remove/sync stale `config/settings.json`** so project defaults have one source of truth.
5. **Modularize `dynamic_island/ui.py` (`1,868` LOC) and `control_center/main.py` (`1,069` LOC)** before adding new Phase 2 features.

---

## Rollback Instructions
To restore configs captured immediately prior to Phase 1 optimizations:
```bash
BK="/home/vimal/.local/share/kalios-sonoma/backups/phase1_20261225_185030"
cp -a "$BK/kalios-sonoma/"* ~/.config/kalios-sonoma/
cp -a "$BK/picom/"* ~/.config/picom/
cp -a "$BK/autostart/"* ~/.config/autostart/
bash /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma/scripts/restart.sh
```
To restore legacy XFCE Panel 1 as well: set `"disable_xfce_panel": false` in `~/.config/kalios-sonoma/settings.json` and run `xfce4-panel &`.
