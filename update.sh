#!/usr/bin/env bash
# KaliOS Sonoma Edition — Safe, Transactional Update Script
# Never runs sudo, never runs apt upgrade, never overwrites user settings without backup.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

DRY_RUN=0
SKIP_PULL=0
AUTO_YES=0
for arg in "$@"; do
  case "$arg" in
    --check|--dry-run) DRY_RUN=1 ;;
    --skip-pull) SKIP_PULL=1 ;;
    --yes|-y) AUTO_YES=1 ;;
    --help|-h)
      echo "Usage: bash update.sh [--check] [--skip-pull] [--yes]"
      exit 0
      ;;
    *)
      echo "[ERROR] Unknown flag: $arg" >&2
      exit 2
      ;;
  esac
done

echo "=== KaliOS Sonoma Edition — Safe Updater ==="
echo "Installed: $(python3 -m core.version)"

# 1. Dependency pre-check (never installs anything).
echo "--- Dependency Check ---"
python3 -m core.dependency_check >/dev/null || {
  echo "[FAIL] Missing required dependency. Run: python3 -m core.dependency_check"
  exit 1
}
echo "[OK] Required dependencies satisfied"

# 2. Check available Git update (if remote exists).
HAS_GIT=0
PREV_COMMIT=""
if [ -d "${PROJECT_ROOT}/.git" ]; then
  HAS_GIT=1
  PREV_COMMIT="$(git -C "${PROJECT_ROOT}" rev-parse HEAD)"
  if [ "${SKIP_PULL}" -eq 0 ] && git -C "${PROJECT_ROOT}" remote get-url origin >/dev/null 2>&1; then
    echo "--- Checking Remote Updates ---"
    git -C "${PROJECT_ROOT}" fetch --quiet origin || echo "[WARN] Could not fetch origin"
    BEHIND="$(git -C "${PROJECT_ROOT}" rev-list --count HEAD..@{u} 2>/dev/null || echo 0)"
    echo "Commits behind upstream: ${BEHIND}"
    if [ "${BEHIND}" -gt 0 ]; then
      git -C "${PROJECT_ROOT}" log --oneline HEAD..@{u}
    fi
  else
    echo "[INFO] No git remote update requested (or no origin remote configured)."
  fi
fi

# 3. Preview configuration migration (non-destructive).
echo "--- Configuration Migration Check ---"
python3 - "${DRY_RUN}" <<'PY'
import sys
from core import USER_SETTINGS_PATH
from core.migrations import migrate_config_file

dry = sys.argv[1] == "1"
if USER_SETTINGS_PATH.is_file():
    res = migrate_config_file(USER_SETTINGS_PATH, dry_run=True)
    if res.get("ok"):
        if res.get("from_version") == res.get("to_version"):
            print(f"[OK] User config already at schema v{res['to_version']}")
        else:
            print(f"[INFO] Migration available: v{res['from_version']} -> v{res['to_version']}")
            for n in res.get("notes", []):
                print(f"       - {n}")
    else:
        print(f"[WARN] Migration preview failed: {res.get('error')}")
else:
    print("[INFO] No user config file yet (defaults will be used).")
PY

if [ "${DRY_RUN}" -eq 1 ]; then
  echo "=== Dry-run complete (no changes applied) ==="
  exit 0
fi

# 4. Require confirmation unless --yes was passed.
if [ "${AUTO_YES}" -eq 0 ]; then
  read -r -p "Proceed with backup, migration, and safe restart? [y/N]: " CONFIRM
  if [[ ! "${CONFIRM}" =~ ^[Yy]$ ]]; then
    echo "[INFO] Update cancelled by user."
    exit 0
  fi
fi

# 5. Mandatory verified backup before changing anything.
echo "--- Creating Pre-Update Backup ---"
bash "${PROJECT_ROOT}/scripts/backup.sh"

# 6. Optional fast-forward pull with SemVer compatibility gate.
PULLED=0
if [ "${HAS_GIT}" -eq 1 ] && [ "${SKIP_PULL}" -eq 0 ] && git -C "${PROJECT_ROOT}" remote get-url origin >/dev/null 2>&1; then
  if [ -n "$(git -C "${PROJECT_ROOT}" status --porcelain)" ]; then
    echo "[WARN] Working tree is dirty; skipping git pull to protect local changes."
  else
    OLD_VER="$(cat "${PROJECT_ROOT}/VERSION" 2>/dev/null || echo 0.0.0-dev)"
    git -C "${PROJECT_ROOT}" pull --ff-only
    NEW_VER="$(cat "${PROJECT_ROOT}/VERSION" 2>/dev/null || echo 0.0.0-dev)"
    python3 -c "import sys; from core.version import is_upgrade_compatible; ok, msg = is_upgrade_compatible('${OLD_VER}', '${NEW_VER}'); print('[INFO]', msg); sys.exit(0 if ok else 1)" || {
      echo "[FAIL] Incompatible version bump; rolling back to ${PREV_COMMIT}."
      git -C "${PROJECT_ROOT}" reset --hard "${PREV_COMMIT}"
      exit 1
    }
    PULLED=1
  fi
fi

# 7. Apply config schema migration atomically (creates .pre_migrate_*.bak).
python3 - <<'PY'
from core import USER_SETTINGS_PATH
from core.config_manager import ConfigManager
from core.migrations import migrate_config_file

if USER_SETTINGS_PATH.is_file():
    res = migrate_config_file(USER_SETTINGS_PATH, dry_run=False)
    if not res.get("ok"):
        raise SystemExit(f"[FAIL] Config migration failed: {res.get('error')}")
    if res.get("migrated"):
        print(f"[OK] Migrated v{res['from_version']} -> v{res['to_version']} (backup: {res['backup']})")
    else:
        print(f"[OK] Config schema v{res['to_version']} unchanged")
cfg = ConfigManager()
print(f"[OK] Validated config ({len(cfg.warnings)} warning(s))")
PY

# 8. Restart affected KaliOS components cleanly & verify health.
if [ -n "${DISPLAY:-}" ]; then
  echo "--- Restarting KaliOS Components ---"
  bash "${PROJECT_ROOT}/scripts/restart.sh"
  sleep 2
  if ! "${PROJECT_ROOT}/scripts/kalios-doctor"; then
    echo "[WARN] Post-update doctor reported failures. Previous commit: ${PREV_COMMIT:-n/a}"
    echo "       Restore backup via docs/DISASTER_RECOVERY_PLAN.md if needed."
    if [ "${PULLED}" -eq 1 ] && [ -n "${PREV_COMMIT}" ]; then
      echo "       To rollback code: git -C '${PROJECT_ROOT}' reset --hard ${PREV_COMMIT} && bash '${PROJECT_ROOT}/scripts/restart.sh'"
    fi
    exit 1
  fi
fi

echo "=== Safe update complete ==="
