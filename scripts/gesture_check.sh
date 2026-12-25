#!/usr/bin/env bash
# KaliOS Sonoma Edition — Touchpad & Gesture Engine Checker
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"
python3 -m gestures.gesture_manager --status
echo "Running gesture daemon:"
pgrep -af "evdev_daemon|gesture_manager|touchegg|libinput-gestures" | grep -v grep || echo "  (none)"
