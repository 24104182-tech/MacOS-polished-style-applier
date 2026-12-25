#!/usr/bin/env bash
# KaliOS Sonoma Edition — Complete Project Diagnostics
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "=== 1. SYSTEM & MODULES ==="
bash "${SCRIPT_DIR}/diagnostics.sh"
echo ""
echo "=== 2. COMPOSITOR CHECK ==="
bash "${SCRIPT_DIR}/compositor_check.sh"
echo ""
echo "=== 3. PROCESS AUDIT ==="
bash "${SCRIPT_DIR}/process_audit.sh"
echo ""
echo "=== 4. GESTURE CHECK ==="
bash "${SCRIPT_DIR}/gesture_check.sh"
