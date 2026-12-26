# KaliOS — Sonoma Edition · Post-Release Phase 5 Pre-Audit

**Date:** 2026-12-26 +05:30  
**Project Root:** `/home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma`  
**Base Branch:** `release/v1.0.0-rc1` (`9c837d4`) → new branch **`feat/maintenance-p5`** (preserving `main`, `feat/post-release-p1`, `feat/post-release-p2`, and `release/v1.0.0-rc1`)

---

## 1. Release Status Check
- **`v1.0.0` Git tag:** **NOT CREATED** (`git tag -l` empty).
- **`main`:** `b50696f` (Phase 1–5 baseline; RC1 not merged yet).
- **Git remotes:** None configured (`git remote -v` empty) — remote GitHub Actions CI is unavailable; local reproducible CI (`scripts/ci_check.sh`) is the appropriate solution.
- **Prior verdict:** `CONDITIONALLY READY FOR v1.0.0` (`95/100`), pending user physical reboot/suspend/tactile checks. Because `v1.0.0` is not approved/tagged, all Phase 5 maintenance work stays on `feat/maintenance-p5` with version **`1.0.0-rc1`**.

## 2. Live 15-Hour Overnight Soak Observation (`up 16:19`)
| Process | PID | RSS | CPU | Elapsed |
| :--- | ---: | ---: | ---: | ---: |
| `picom` (`v13`) | `36203` | `63,412 KB` (`61.9 MB`) | `0.1%` | `15:23:09` |
| `dynamic_island.main` | `48884` | `64,944 KB` (`63.4 MB`) | `0.0%` | `14:59:03` |
| `dock.liquid_dock` | `48886` | `53,160 KB` (`51.9 MB`) | `0.0%` | `14:59:03` |
| `cursor_scaler.shake_cursor` | `48888` | `41,752 KB` (`40.8 MB`) | `0.1%` | `14:59:03` |
| `gestures.evdev_daemon` | `48889` | `19,556 KB` (`19.1 MB`) | `0.0%` | `14:59:03` |
| `control_center.status_pill` | `58428` | `71,580 KB` (`69.9 MB`) | `0.0%` | `14:42:01` |
| `task_view.main` *(on-demand)* | `98025` | `82,776 KB` (`80.8 MB`) | `0.9%` | `01:05` |
| **Core 6 Subtotal (excl. overlay)** | — | **`314,404 KB` (`307.0 MB`)** | `0.2%` | **`0` zombies, `0` dupes** |
| **Python 5 Core Subtotal** | — | **`250,992 KB` (`245.1 MB`)** | `0.1%` | Well below `319.8 MB` baseline |

- **System memory (`free -h`):** `7.5Gi` total · `3.3Gi` used · `4.2Gi` available · `1.0Gi` swap used.

## 3. Infrastructure Gaps Identified
1. **Version drift:** `core/__init__.py` hardcoded `APP_VERSION = "1.0.0"` while `releases/v1.0.0/VERSION` read `1.0.0-rc1`; no central root `VERSION` file or version CLI existed.
2. **Unversioned config schema:** `config/default_config.json` & `config/settings.json` lacked `schema_version` and an explicit migration registry with pre-migration backup.
3. **Incomplete dependency manifest:** `requirements.txt` omitted `python3-evdev`, `brightnessctl`, `rfkill`, `xprop`, `wmctrl`, `import` (ImageMagick), `nmcli`, `bluetoothctl`, `pactl`, `xfce4-appfinder`, `qt5ct`/`qt6ct`, and lacked a checker script.
4. **No unified read-only diagnostic command:** Individual scripts existed (`process_audit.sh`, `compositor_check.sh`, `diagnostics.sh`), but no single `kalios-doctor` with structured `PASS`/`WARNING`/`FAIL` and `--json`.
5. **Fragile `update.sh`:** No `--check` dry-run, no pre-update backup, no migration check, no post-update verification, and no rollback path.
6. **No CI / single maintenance test runner:** No Git remote for GitHub Actions and no single `scripts/ci_check.sh` / `scripts/run_maintenance_tests.sh`.
