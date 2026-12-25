# KaliOS — Sonoma Edition · Recovery & Failure Test Report

**Date:** 2026-12-25 +05:30 · All tests executed safely without disrupting user settings or active apps.

| # | Scenario | Result | Evidence |
| ---: | :--- | :---: | :--- |
| 1 | Single-daemon quit & recovery (`status_pill`) | **PASS** | Quit via IPC (`{'ok': True}`), restarted via `scripts/start.sh` (`PID 48887 → 58428`), `duplicate issues: 0`, `ZOMBIES=0` |
| 2 | Stale Unix socket cleanup (`UnixIPCServer`) | **PASS** | Pre-existing garbage `stale.sock` unlinked, rebound mode `0600`, served `{'ok': True, 'action': 'ping'}`, unlinked on `stop()` |
| 3 | Malformed IPC payload (`{malformed`) | **PASS** | Live `dynamic_island.sock` returned `{"ok": false, "error": "malformed JSON: ..."}` and stayed healthy |
| 4 | Unreachable IPC socket | **PASS** | `send_ipc_command()` returned `None` cleanly with zero crash |
| 5 | Corrupt JSON config isolation | **PASS** | Temp `{bad-json` renamed to `settings.json.corrupt`; loaded valid defaults (`overlay_idle_exit_s=180`) |
| 6 | Verified backup archive `/tmp` restore | **PASS** | `kalios_backup_20261225_200650.tar.gz` (`8.1K`, `0600`) passed `sha256sum -c OK` and byte-matched `~/.config/kalios-sonoma/settings.json` |
| 7 | Release tarball sandbox extraction | **PASS** | `releases/v1.0.0/kalios-sonoma-v1.0.0-rc1.tar.gz` extracted to `/tmp`, `CLEAN_NO_FORBIDDEN_FILES`, `32/32` tests passed |
| 8 | Overlay exit cleanup (`task_view`, `control_center`) | **PASS** | `BOTH_EXITED_CLEANLY`; idle returned to exact `6` core daemons (`440.2 MB`) |

### Not Tested Destructively
- Full live `scripts/restore_backup.sh` overwrite on active desktop (syntax checked & sandbox byte-diff tested instead).
- Hard power-loss recovery.
