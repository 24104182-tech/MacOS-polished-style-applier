# KaliOS — Sonoma Edition · Configuration Migration Report

## Schema Versioning (`core/migrations.py`)
- **Current schema version:** `CURRENT_SCHEMA_VERSION = 1`.
- **Registry:** `MIGRATIONS = {0: _migrate_v0_to_v1}`.
- **Migration `v0 -> v1` actions (non-destructive):**
  - Adds missing `dock.use_liquid_dock = true`.
  - Adds missing `control_center.accent_mode = "amber"`.
  - Adds missing `system.overlay_idle_exit_s = 180` and `system.log_level = "INFO"`.
  - Renames legacy `dynamic_island.top_offset` → `top_margin` (preserving value).
  - Sets `schema_version = 1`.

## Safety Guarantees
- **Automatic backup:** `backup_config_file()` creates `<name>.pre_migrate_<ts>.bak` with mode `0600` before every write.
- **Atomic writes:** Uses `tempfile.mkstemp()` + `fsync()` + `chmod(0600)` + `os.replace()`.
- **Future schema protection:** Rejects files where `schema_version > CURRENT_SCHEMA_VERSION`.
- **Corrupt JSON protection:** Fails cleanly without overwriting the file.
- **Idempotency:** Re-running migration on schema `v1` is a safe no-op (`migrated: False`).

## Testing Evidence (`tests/test_maintenance_p5.py`)
All migration tests executed strictly inside `tempfile.TemporaryDirectory()` (active `~/.config/kalios-sonoma/settings.json` was **never** modified):
- `test_config_migration_v0_to_v1_preserves_user_prefs` — **PASS**
- `test_config_migration_file_backup_and_dry_run` — **PASS** (verified `0600` backup + idempotency)
- `test_config_migration_rejects_future_schema_and_corrupt_json` — **PASS**
