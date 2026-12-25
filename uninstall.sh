#!/usr/bin/env bash
# KaliOS Sonoma Edition — Safe Interactive Uninstaller
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

echo "=========================================="
echo "   KaliOS Sonoma Edition — Uninstaller"
echo "=========================================="
echo "This will:"
echo "  - Stop KaliOS Dynamic Island & Top Bar"
echo "  - Remove ~/.config/autostart/kalios-sonoma.desktop"
echo "  - Restore backed-up XFCE theme, Picom, and Plank settings"
echo "  - Preserve your personal files and Kali Linux packages"
echo ""
read -r -p "Proceed with uninstall? [y/N]: " CONFIRM
if [[ ! "${CONFIRM}" =~ ^[Yy]$ ]]; then
  echo "Aborted."
  exit 0
fi

bash "${PROJECT_ROOT}/scripts/restore_backup.sh"

read -r -p "Remove KaliOS user config directory (~/.config/kalios-sonoma)? [y/N]: " RM_CFG
if [[ "${RM_CFG}" =~ ^[Yy]$ ]]; then
  rm -rf "${HOME}/.config/kalios-sonoma"
  echo "[OK] Removed ~/.config/kalios-sonoma"
fi

echo "[OK] KaliOS Sonoma Edition has been removed cleanly."
echo "Project files remain in ${PROJECT_ROOT} (delete manually if desired)."
