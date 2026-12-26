#!/usr/bin/env bash
# KaliOS Sonoma Edition — Single Command Maintenance Test Runner
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec bash "${PROJECT_ROOT}/scripts/ci_check.sh"
