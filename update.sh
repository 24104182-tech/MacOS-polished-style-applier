#!/usr/bin/env bash
# KaliOS Sonoma Edition — Safe Update Script
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

echo "=== Updating KaliOS Sonoma Edition ==="
if [ -d "${PROJECT_ROOT}/.git" ]; then
  git -C "${PROJECT_ROOT}" status --short
  read -r -p "Pull latest changes with git pull --ff-only? [y/N]: " DO_PULL
  if [[ "${DO_PULL}" =~ ^[Yy]$ ]]; then
    git -C "${PROJECT_ROOT}" pull --ff-only
  fi
else
  echo "[INFO] Not a git clone; re-validating existing configuration and restarting."
fi

python3 - <<'PY'
from core.config_manager import ConfigManager
from compositor.compatibility import detect_picom_capabilities, generate_picom_config
from core.system_detector import detect_system

cfg = ConfigManager()
cfg.save()  # Re-validates and migrates new default keys safely.
rep = detect_system()
caps = detect_picom_capabilities(is_vm_or_sw=rep.is_vm_or_sw_gpu)
conf = generate_picom_config(cfg.data, caps)
print(f"[OK] Config validated and regenerated Picom config: {conf}")
PY

if [ -n "${DISPLAY:-}" ]; then
  bash "${PROJECT_ROOT}/scripts/restart.sh"
fi
echo "=== Update complete ==="
