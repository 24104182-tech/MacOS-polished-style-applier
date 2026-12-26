# KaliOS — Sonoma Edition · Future Development Roadmap

Every proposed item must supply: purpose, resource impact (`+0` permanent daemons preferred), compatibility check, regression tests, rollback plan, and documentation.

## 1. Maintenance Releases (`v1.0.x`)
- Complete manual physical sign-off and tag **`v1.0.0`** on `main`.
- Clear historical pre-fix `NameError` line from `dynamic_island.log` after rotation.
- Add `logger.debug` in `control_center/status_pill.py:380` poll boundary (`BUG-UAT-02`).

## 2. Performance Improvements (`v1.1.x`)
- Reduce `control_center` cold-open time (`2.29s` → `<1.0s`) via lazy controller initialization (`BUG-UAT-01`).
- Optional further split of `dynamic_island/ui.py` (`1,073` LOC) intellihide controller (`BUG-UAT-03`).

## 3. Accessibility & UX
- Keyboard focus rings & high-contrast accent preset for Control Center and Task View.
- Optional font scaling multiplier respecting GTK DPI settings.

## 4. Desktop Integration
- Multi-monitor support (`core/monitors.py` design documented in `reports/post_release_p2/ARCHITECTURE_REFACTOR_REPORT.md`) once an external display is available.
- Optional GitHub Actions CI workflow (`.github/workflows/ci.yml`) running `scripts/ci_check.sh` once a remote repo is configured.

## 5. Optional / Experimental (Isolated Flags Only)
- Hot corners, live workspace thumbnails in Task View, and custom frosted logout dialog remain isolated & disabled by default unless explicitly requested.
