# KaliOS — Sonoma Edition · Final Package Installation Test

**Package:** `releases/v1.0.0/kalios-sonoma-v1.0.0-rc1.tar.gz` (`5.9M`)  
**Built From:** `release/v1.0.0-rc1` (`9c837d4`)  
**Active Desktop Modified?** **NO** (tested strictly in isolated `/tmp` directory)

## Verification Results
| Check | Result | Evidence |
| :--- | :---: | :--- |
| `SHA256SUMS` verification | **PASS** | `kalios-sonoma-v1.0.0-rc1.tar.gz: OK`, `VERSION: OK`, `default_config.json: OK` |
| `VERSION` file content | **PASS** | `1.0.0-rc1` |
| Forbidden files absent (`.git`, `__pycache__`, `*.pyc`, `*.sock`, `*.log`, `*.bak`) | **PASS** | `PKG_CLEAN_NO_FORBIDDEN` |
| Required files present (`install.sh`, `uninstall.sh`, `update.sh`, `scripts/backup.sh`, `scripts/restore_backup.sh`, `docs/INSTALLATION.md`, `docs/RESTORE.md`, `docs/USER_GUIDE.md`, `docs/RELEASE_NOTES_v1.0.0.md`) | **PASS** | `PKG_REQUIRED_FILES_OK` |
| Isolated `/tmp` test execution | **PASS** | **`32/32` tests passed** (`3.880s`, `0` warnings) |
| Clean fresh-user account install | **NOT TESTED** | No separate disposable test account used |

## Important Release Finding
Because this RC1 archive was built on `9c837d4` before Phase 5 (`505096b`), it does **not** yet include `VERSION` at repo root, `core/version.py`, `core/migrations.py`, `core/dependency_check.py`, `scripts/kalios-doctor`, `scripts/ci_check.sh`, or the 7 Phase 5 tests. **Do NOT rename the RC1 tarball to `v1.0.0`.** Rebuild the final archive fresh from `main` after merging `feat/maintenance-p5` and setting `VERSION` to `1.0.0`.
