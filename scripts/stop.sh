#!/usr/bin/env bash
# KaliOS Sonoma Edition — Graceful Stopper
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

python3 - <<'PY'
from core.process_manager import stop_process, send_ipc
from core.panel_sync import DOCK_IPC_SOCKET_PATH, send_socket_cmd
from core import CONTROL_CENTER_SOCKET_PATH, RUNTIME_DIR, TASK_VIEW_SOCKET_PATH

# Ask daemons to exit cleanly via IPC first.
send_ipc({"action": "quit"})
send_socket_cmd(DOCK_IPC_SOCKET_PATH, {"action": "quit"})
send_socket_cmd(TASK_VIEW_SOCKET_PATH, {"action": "quit"})
send_socket_cmd(CONTROL_CENTER_SOCKET_PATH, {"action": "quit"})
send_socket_cmd(RUNTIME_DIR / "status_pill.sock", {"action": "quit"})
for name in ("dynamic_island", "liquid_dock", "status_pill", "cursor_scaler", "task_view", "control_center", "gesture_daemon", "top_bar"):
    ok = stop_process(name, timeout=2.5)
    print(f"[{name}] {'stopped' if ok else 'failed to stop'}")
PY

if [ "${1:-}" = "--all" ]; then
  if pgrep -x picom >/dev/null 2>&1; then
    pkill -TERM -x picom || true
    echo "[picom] stopped"
  fi
  if pgrep -x plank >/dev/null 2>&1; then
    pkill -TERM -x plank || true
    echo "[plank] stopped"
  fi
fi
