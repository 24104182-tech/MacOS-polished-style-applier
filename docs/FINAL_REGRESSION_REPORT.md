# KaliOS — Sonoma Edition · Final Software Regression Report

**Date:** 2026-12-26 +05:30 · **Branch:** `feat/maintenance-p5` (`505096b`)

| Command | Exit Code | Result |
| :--- | :---: | :--- |
| `bash scripts/run_maintenance_tests.sh` *(invokes `scripts/ci_check.sh`)* | `0` | **`=== Local CI PASSED ===`** |
| `python3 -W default -m unittest discover -s tests -q` | `0` | **`Ran 39 tests in 4.386s — OK`** (`0` warnings, `0` errors) |
| `python3 -m compileall -q` (12 packages + `tests/`) | `0` | **PASS** |
| Config schema `v1` validation | `0` | **`[OK] Config schema v1 valid (0 warnings)`** |
| `python3 -m core.dependency_check` | `0` | **`22 PASS, 4 WARNING (optional), 0 FAIL`** |
| Local markdown link validator (`docs/*.md`) | `0` | **`29/29` links verified (`0` broken)** |
| `./scripts/kalios-doctor` | `0` | **`19 PASS, 2 WARNING, 0 FAIL`** |
| `bash scripts/process_audit.sh` | `0` | **`duplicate issues: 0`**, `0` zombies |
| `bash scripts/compositor_check.sh` | `0` | **`[OK] Compositor state healthy`** (`Picom v13`, `xfwm4 use_compositing=false`) |
| `ss -tulpn` listener check | `0` | **`0` KaliOS listeners** (`PID 2808` = stock `/usr/bin/wsdd`) |

No software regressions detected.
