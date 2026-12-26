# KaliOS — Sonoma Edition · Safe Update System Design

## Separation of Concerns
`update.sh` updates **only KaliOS** — it never runs `sudo`, never runs `apt upgrade`, and never modifies Kali Linux system packages. Background auto-updating is intentionally disabled.

## Update Workflow (`bash update.sh`)
1. **Flags:** `--check` / `--dry-run` (read-only preview), `--skip-pull`, `--yes`, `--help`.
2. **Dependency Pre-Check:** Calls `python3 -m core.dependency_check` (never installs packages automatically).
3. **Remote Update Inspection:** If a Git `origin` remote exists, fetches and shows commits behind upstream before applying anything.
4. **Migration Preview:** Runs `migrate_config_file(..., dry_run=True)` and lists every pending schema step.
5. **User Confirmation:** Prompts `[y/N]` before making changes (unless `--yes`).
6. **Mandatory Backup:** Calls `scripts/backup.sh` (creates checksummed mode-`0600` archive).
7. **SemVer Gate & Pull:** Only pulls `--ff-only` on a clean working tree; verifies `is_upgrade_compatible(old, new)` and rolls back to `PREV_COMMIT` on mismatch.
8. **Atomic Config Migration:** Writes migrated settings with mode-`0600` `.pre_migrate_<ts>.bak` backup and `os.replace()`.
9. **Restart & Verification:** Calls `scripts/restart.sh` and runs `./scripts/kalios-doctor`. On failure, prints exact rollback commands including `PREV_COMMIT`.

## Live Dry-Run Verification
`bash update.sh --check --skip-pull` passed cleanly on 2026-12-26, reporting:
- Installed version: `1.0.0-rc1 [pre-release]`
- Required dependencies: satisfied
- Pending user config migration: `v0 -> v1` (`Set schema_version=1`) — live file untouched.
