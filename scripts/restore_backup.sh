#!/usr/bin/env bash
# KaliOS Sonoma Edition — Emergency Recovery & Backup Restore Script
# Safe to run even from a TTY or XFCE recovery session if KaliOS fails to start.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BACKUP_DIR="${HOME}/.local/share/kalios-sonoma/backups"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

echo "=== KaliOS Sonoma Emergency Recovery ==="

# 1. Stop KaliOS processes and Picom cleanly
bash "${SCRIPT_DIR}/stop.sh" --all || true

# 2. Remove autostart entry so broken state cannot loop on next login
AUTOSTART_FILE="${HOME}/.config/autostart/kalios-sonoma.desktop"
if [ -f "${AUTOSTART_FILE}" ]; then
  rm -f "${AUTOSTART_FILE}"
  echo "[OK] Removed autostart entry: ${AUTOSTART_FILE}"
fi

# 3. Restore XFWM4 built-in compositing immediately
if [ -n "${DISPLAY:-}" ] && command -v xfconf-query >/dev/null 2>&1; then
  xfconf-query -c xfwm4 -p /general/use_compositing -s true >/dev/null 2>&1 || true
  echo "[OK] Re-enabled XFCE built-in compositor."
fi

# 4. Restore latest backups if available
if [ -d "${BACKUP_DIR}" ]; then
  LATEST_XFCE="$(ls -1t "${BACKUP_DIR}"/pre_apply_*.json 2>/dev/null | head -n 1 || true)"
  if [ -n "${LATEST_XFCE}" ]; then
    python3 -c "
from pathlib import Path
from core.theme_manager import restore_xfce_appearance
ok, msg = restore_xfce_appearance(Path('${LATEST_XFCE}'))
print('[XFCE]', msg)
"
  fi

  LATEST_PICOM="$(ls -1t "${BACKUP_DIR}"/picom.conf.*.bak 2>/dev/null | head -n 1 || true)"
  if [ -n "${LATEST_PICOM}" ]; then
    mkdir -p "${HOME}/.config/picom"
    cp -f "${LATEST_PICOM}" "${HOME}/.config/picom/picom.conf"
    echo "[OK] Restored Picom backup: ${LATEST_PICOM}"
  fi

  LATEST_PLANK="$(ls -1dt "${BACKUP_DIR}"/plank_* 2>/dev/null | head -n 1 || true)"
  if [ -n "${LATEST_PLANK}" ]; then
    python3 -c "
from pathlib import Path
from dock.plank_manager import restore_plank_config
ok, msg = restore_plank_config(Path('${LATEST_PLANK}'))
print('[Plank]', msg)
"
  fi
else
  echo "[INFO] No backup directory found at ${BACKUP_DIR}."
fi

echo "=== Recovery complete. You may restart XFCE panel with: xfce4-panel -r ==="
