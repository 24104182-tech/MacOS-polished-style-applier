#!/usr/bin/env bash
# KaliOS Sonoma Edition — Compositor & Picom Conflict Checker
set -euo pipefail
echo "Picom version: $(picom --version 2>/dev/null || echo 'not installed')"
PICOM_CNT="$(pgrep -xc picom 2>/dev/null || echo 0)"
echo "Running picom instances: ${PICOM_CNT}"
if [ -n "${DISPLAY:-}" ] && command -v xfconf-query >/dev/null 2>&1; then
  XFWM_COMP="$(xfconf-query -c xfwm4 -p /general/use_compositing 2>/dev/null || echo 'unknown')"
  echo "XFWM4 compositing enabled: ${XFWM_COMP}"
  if [ "${PICOM_CNT}" -gt 0 ] && [ "${XFWM_COMP}" = "true" ]; then
    echo "[CONFLICT] Both Picom and XFWM4 compositing are enabled!"
    exit 1
  fi
fi
if [ -f "${HOME}/.config/picom/picom.conf" ]; then
  echo "Active Picom config: ${HOME}/.config/picom/picom.conf"
  grep -E "^(backend|vsync|blur-method|blur-strength|blur-background|corner-radius|shadow) " "${HOME}/.config/picom/picom.conf" || true
fi
echo "[OK] Compositor state healthy."
