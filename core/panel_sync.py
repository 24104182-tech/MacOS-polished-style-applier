"""Shared IPC helper for synchronized reveal/hide across Top Island, Top-Right Status Pill, and Bottom Liquid Dock."""

from __future__ import annotations

import json
import socket
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from core import IPC_SOCKET_PATH, RUNTIME_DIR

DOCK_IPC_SOCKET_PATH = RUNTIME_DIR / "liquid_dock.sock"
TOP_BAR_IPC_SOCKET_PATH = RUNTIME_DIR / "top_bar.sock"
STATUS_PILL_IPC_SOCKET_PATH = RUNTIME_DIR / "status_pill.sock"


def send_socket_cmd(socket_path: Path, payload: Dict[str, Any], timeout: float = 0.25) -> Optional[Dict[str, Any]]:
    if not socket_path.exists():
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(socket_path))
            sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            raw = sock.recv(2048).decode("utf-8", errors="ignore").strip()
            return json.loads(raw) if raw else {"ok": True}
    except (OSError, json.JSONDecodeError):
        return None


def broadcast_panel_visibility(visible: bool, source: str = "") -> None:
    """Tell peer panels (Dynamic Island, Status Pill, Top Bar, Liquid Dock) to show or tuck together."""
    action = "sync_show" if visible else "sync_hide"
    targets = []
    if source != "dynamic_island":
        targets.append(IPC_SOCKET_PATH)
    if source != "status_pill":
        targets.append(STATUS_PILL_IPC_SOCKET_PATH)
    if source != "liquid_dock":
        targets.append(DOCK_IPC_SOCKET_PATH)
    if source != "top_bar":
        targets.append(TOP_BAR_IPC_SOCKET_PATH)

    def _send_all() -> None:
        for sock_path in targets:
            send_socket_cmd(sock_path, {"action": action, "source": source}, timeout=0.20)

    threading.Thread(target=_send_all, daemon=True).start()
