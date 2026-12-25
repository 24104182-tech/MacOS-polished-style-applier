#!/usr/bin/env bash
# KaliOS Sonoma Edition — Safe Backup + Repair Utility
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BACKUP_DIR="${HOME}/.local/share/kalios-sonoma/backups"
TS="$(date +%Y%m%d_%H%M%S)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

if [ "$(id -u)" -eq 0 ]; then
  echo "[ERROR] Run repair.sh as your normal desktop user, not root." >&2
  exit 1
fi

echo "=== KaliOS Safe Repair Utility ==="
echo "1. Backing up current config into ${BACKUP_DIR}..."
mkdir -p "${BACKUP_DIR}"
[ -f "${HOME}/.config/kalios-sonoma/settings.json" ] && cp -f "${HOME}/.config/kalios-sonoma/settings.json" "${BACKUP_DIR}/settings.json.${TS}.bak"
[ -f "${HOME}/.config/picom/picom.conf" ] && cp -f "${HOME}/.config/picom/picom.conf" "${BACKUP_DIR}/picom.conf.${TS}.bak"

echo "2. Proposed repairs:"
echo "   - Stop duplicate or stale KaliOS processes"
echo "   - Validate & repair settings.json (with defaults fallback)"
echo "   - Regenerate scoped-blur Picom v13 config (balanced profile)"
echo "   - Ensure XFWM4 compositing is off while Picom runs (auto-restore on fail)"
echo "   - Restart KaliOS cleanly in low-RAM mode"
read -r -p "Apply these repairs? [y/N]: " CONFIRM
if [[ ! "${CONFIRM}" =~ ^[Yy]$ ]]; then
  echo "Aborted. Backups preserved in ${BACKUP_DIR}."
  exit 0
fi

bash "${SCRIPT_DIR}/stop.sh" --all || true
python3 - <<'PY'
from core.config_manager import ConfigManager
from core.system_detector import detect_system
from compositor.compatibility import USER_PICOM_CONF, detect_picom_capabilities, generate_picom_config

cfg = ConfigManager()
cfg.save()
rep = detect_system()
caps = detect_picom_capabilities(is_vm_or_sw=rep.is_vm_or_sw_gpu)
conf = generate_picom_config(cfg.data, caps, output_path=USER_PICOM_CONF)
print("Regenerated Picom config:", conf)
PY
bash "${SCRIPT_DIR}/start.sh"
echo "=== Repair complete. Verify with: bash ${SCRIPT_DIR}/full_diagnostics.sh ==="
