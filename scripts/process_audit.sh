#!/usr/bin/env bash
# KaliOS Sonoma Edition — Duplicate Process & Orphan Audit (excludes grep/bash wrappers)
set -euo pipefail
check_proc() {
  local label="$1"
  local pattern="$2"
  local matches
  matches="$(pgrep -af "$pattern" 2>/dev/null | grep -vE "bash -c|pgrep|process_audit" || true)"
  local cnt=0
  if [ -n "$matches" ]; then
    cnt="$(printf '%s\n' "$matches" | wc -l)"
  fi
  if [ "$cnt" -gt 1 ]; then
    echo "[WARN] Duplicate ${label}: ${cnt}"
    echo "$matches"
    ISSUES=$((ISSUES + 1))
  elif [ "$cnt" -eq 1 ]; then
    echo "[OK]   ${label}: 1 running"
  else
    echo "[IDLE] ${label}: not running"
  fi
}
ISSUES=0
check_proc "picom" "(^|/)picom( |$)"
check_proc "dynamic_island" "python3 -m dynamic_island.main"
check_proc "liquid_dock" "python3 -m dock.liquid_dock"
check_proc "status_pill" "python3 -m control_center.status_pill"
check_proc "cursor_scaler" "python3 -m cursor_scaler.shake_cursor"
check_proc "task_view" "python3 -m task_view.main"
check_proc "control_center" "python3 -m control_center.main"
check_proc "evdev_daemon" "python3 -m gestures.evdev_daemon"
check_proc "plank" "^plank"
echo "Audit complete (duplicate issues: ${ISSUES})"
