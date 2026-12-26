# KaliOS — Sonoma Edition · Diagnostics Guide (`kalios-doctor`)

## Usage
```bash
./scripts/kalios-doctor           # Human-readable read-only health check
./scripts/kalios-doctor --json    # Structured JSON output for scripts
./scripts/kalios-doctor --version # Print tool & KaliOS version
```

## Properties
- **Read-only by default:** Never modifies files, restarts services, or installs packages.
- **Zero extra daemons:** Runs on demand and exits immediately.
- **No secrets:** Filters log scans against password/secret/token patterns and reports counts only.
- **Exit code:** `0` when `FAIL == 0`, `1` when any check reports `FAIL`.

## Checks Performed
1. Version & Git branch/commit (`VERSION`).
2. Desktop environment & session type (`XFCE / x11`).
3. Core 6 daemon process counts, duplicates, zombies, and aggregate RSS.
4. All 6 IPC sockets (`0600` permission check + live `status` ping).
5. User config validity, raw `schema_version`, and `0600` file permissions.
6. Available RAM (`/proc/meminfo`).
7. Recent error/traceback marker count in `/run/user/1000/kalios-sonoma/*.log`.
8. Required vs optional dependency summary (`core/dependency_check.py`).

## Latest Verified Output (2026-12-26)
`19 PASS, 2 WARNING, 0 FAIL` (warnings: `1` historical pre-fix `NameError` marker in `dynamic_island.log`, `4` optional fallback binaries absent).
