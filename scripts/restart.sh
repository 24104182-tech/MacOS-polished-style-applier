#!/usr/bin/env bash
# KaliOS Sonoma Edition — Restart Helper
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "${SCRIPT_DIR}/stop.sh"
sleep 0.5
bash "${SCRIPT_DIR}/start.sh"
