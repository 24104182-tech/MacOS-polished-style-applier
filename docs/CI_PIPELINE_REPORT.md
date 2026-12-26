# KaliOS — Sonoma Edition · CI Pipeline Report

## Remote CI Limitation
`git remote -v` returns empty — no GitHub/GitLab remote or credentials are configured. Therefore, remote GitHub Actions workflows cannot run automatically today. No secrets or private configs are uploaded anywhere.

## Local Reproducible CI (`scripts/ci_check.sh`)
Single documented command (aliased by `scripts/run_maintenance_tests.sh`):
```bash
bash scripts/run_maintenance_tests.sh
```

### Checks Executed
1. **Version consistency:** `python3 -m core.version` (reads `VERSION`).
2. **Python syntax compilation:** `python3 -m compileall -q` across all 12 source packages + `tests/`.
3. **Full unit & maintenance test suite:** `python3 -W default -m unittest discover -s tests -q`.
4. **Config schema validation:** Verifies `config/default_config.json` & `config/settings.json` match `CURRENT_SCHEMA_VERSION` with `0` warnings.
5. **Dependency check:** `python3 -m core.dependency_check` (`0` required failures).
6. **Documentation link check:** Validates all local markdown links under `docs/`.

### Verified Run Result (2026-12-26)
**`=== Local CI PASSED ===`** — **`39/39` tests**, `0` warnings, `0` required dependency failures, **`28/28` local doc links valid**.

## Future GitHub Actions Blueprint
Once pushed to GitHub, add `.github/workflows/ci.yml` running `bash scripts/ci_check.sh` on `ubuntu-latest` (with `xvfb` and apt GTK3 packages) on every PR to `main`.
