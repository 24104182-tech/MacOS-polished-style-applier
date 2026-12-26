# KaliOS — Sonoma Edition · Maintenance Test Report

**Date:** 2026-12-26 +05:30 · **Branch:** `feat/maintenance-p5` · **Runner:** `bash scripts/run_maintenance_tests.sh`

## Suite Results
- **Version consistency:** `KaliOS Sonoma Edition 1.0.0-rc1 [pre-release]` — **PASS** (`0` `RuntimeWarning`)
- **Python syntax (`compileall`):** 12 packages + `tests/` — **PASS**
- **Unit & maintenance tests (`unittest`):** **`39/39` passed** (`4.375s`, `0` failures, `0` errors, `0` warnings)
  - New `tests/test_maintenance_p5.py` (`7` tests): central version match, SemVer upgrade compatibility rules, `v0→v1` migration preserving user prefs, atomic file migration + `0600` backup + dry-run + idempotency, future-schema & corrupt-JSON rejection, dependency checker (`0` required failures), `kalios-doctor --version` + `update.sh --check` + `python3 -W error -m core.version`.
- **Config schema validation:** `schema_version = 1`, `0` warnings — **PASS**
- **Dependency check:** `22 PASS, 4 WARNING (optional), 0 FAIL` — **PASS**
- **Documentation local links:** `28/28` valid (`0` broken) — **PASS**
- **Live `update.sh --check --skip-pull`:** Detected `v0 -> v1` migration on user config without modifying it — **PASS**
- **Live `./scripts/kalios-doctor`:** `19 PASS, 2 WARNING, 0 FAIL` — **PASS**

## 15-Hour Overnight Resource Soak Observation
| Metric | Initial P1 Baseline | P4 RC1 Fresh | P5 Overnight (`15h+` uptime) |
| :--- | ---: | ---: | ---: |
| Core 6 Total RSS | `581.3 MB` | `440.2 MB` | **`307.0 MB`** |
| Python 5 Core RSS | — | `320.2 MB` | **`245.1 MB`** |
| Core CPU Usage | — | `~0.1–2.8%` | **`0.0–0.1%`** |
| Zombies / Duplicates | `1` / `0` | `0` / `0` | **`0` / `0`** |

*(Cold memory pages were paged out naturally over `15+` hours; zero memory leak, zero crash, zero zombie accumulation.)*
