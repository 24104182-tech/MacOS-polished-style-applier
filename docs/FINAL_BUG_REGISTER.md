# KaliOS — Sonoma Edition · Final Bug Register

## Open Issues (0 P0, 0 P1, 0 P2, 4 P3)
| ID | Sev | Component | Description | Status / Mitigation |
| :--- | :---: | :--- | :--- | :--- |
| `BUG-UAT-01` | **P3** | `control_center/main.py` | Cold open after `180s` idle reap takes `~2.29s` (warm open instant) | Tradeoff for ~`90 MB` RAM savings; toggle `system.preload_overlays: true` if desired |
| `BUG-UAT-02` | **P3** | `control_center/status_pill.py:380` | Silent `except Exception` in background poll loop (non-fatal) | Low risk; add `logger.debug` in future minor release |
| `BUG-UAT-03` | **P3** | `dynamic_island/ui.py` | `1,073` LOC after `-43.6%` split (still largest module) | Optional future split of Wnck intellihide controller |
| `BUG-UAT-04` | **P3** | `dynamic_island.log` | Historical `NameError: RUNTIME_DIR` entry from pre-fix P2 attempt | Fixed in `84f1583`; harmless historical line in log |

## Previously Resolved (Verified Closed)
- `BUG-TV-02` (P2) — Task View cold-open async preview delay (`cc1603c`).
- `BUG-DI-01` (P2) — Dynamic Island rapid collapse/expand tab race (`cc1603c`).
- `BUG-CFG-01` (P2) — Stale repo `config/settings.json` schema (`cc1603c`, `975af75` → `135/135` identical keys).
- `BUG-P2-ZOMBIE-01` (P2) — `evdev_daemon` zombie child reaping (`d0c06ee`).
- `BUG-P4-01` (P1) — GTK 3.0 / 4.0 `settings.ini` sync (`0453d7a`).
- `BUG-P4-02` (P2) — Detached UI launcher zombie leak (`0453d7a`).
- `BUG-P4-03` (P2) — `xfce4-appfinder` fallback when `xfce4-panel` retired (`0453d7a`).
- `BUG-P4-04` (P2) — Colliding `/xfwm4/custom` bindings (`0453d7a`).
- `BUG-P4-05` (P3) — `qt5ct`/`qt6ct` icon theme → `WhiteSur-dark` (`66c52d5`).
- `BUG-P4-06` (P3) — `xfwm4 /general/workspace_names` trimmed `10 → 4` (`66c52d5`).
- `PyGIWarning` (P3) — `gi.require_version("Gdk", "3.0")` in `shortcuts_dialog.py` (`66c52d5`).
- `ARCH-01` (Tech Debt) — Top 3 monoliths split (`-37.1%` LOC), `except Exception` `79 → 8` (`-89.9%`), unified `core/ipc.py`, `core/logging_config.py` (`f3b8fcc`).
