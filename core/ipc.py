"""Reusable local Unix domain socket IPC server & live settings reload broadcaster."""

from __future__ import annotations

import json
import logging
import os
import socket
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Optional, Tuple

from core import (
    CONTROL_CENTER_SOCKET_PATH,
    GESTURE_SOCKET_PATH,
    IPC_SOCKET_PATH,
    TASK_VIEW_SOCKET_PATH,
)
from core.panel_sync import DOCK_IPC_SOCKET_PATH, STATUS_PILL_IPC_SOCKET_PATH

logger = logging.getLogger("kalios.ipc")

# Settings that inherently require restarting a daemon or compositor.
RESTART_REQUIRED_KEYS: Tuple[Tuple[str, str], ...] = (
    ("effects", "profile"),
    ("effects", "backend"),
    ("effects", "compositor"),
    ("dock", "use_liquid_dock"),
    ("system", "start_picom"),
    ("system", "preload_overlays"),
    ("system", "start_plank"),
    ("gestures", "backend"),
)

LIVE_RELOAD_TARGETS: Tuple[Tuple[str, Path], ...] = (
    ("dynamic_island", IPC_SOCKET_PATH),
    ("liquid_dock", DOCK_IPC_SOCKET_PATH),
    ("status_pill", STATUS_PILL_IPC_SOCKET_PATH),
    ("control_center", CONTROL_CENTER_SOCKET_PATH),
    ("task_view", TASK_VIEW_SOCKET_PATH),
    ("evdev_daemon", GESTURE_SOCKET_PATH),
)

_RELOAD_LOCK = threading.Lock()
_LAST_RELOAD_TS = 0.0
_RELOAD_DEBOUNCE_S = 0.25


def validate_ipc_message(raw: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Parse and validate an incoming IPC JSON command object."""
    text = (raw or "").strip()
    if not text:
        return None, "empty IPC payload"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, f"malformed JSON: {exc.msg}"
    if not isinstance(data, dict):
        return None, "IPC payload must be a JSON object"
    action = data.get("action")
    if not isinstance(action, str) or not action.strip():
        return None, "missing or invalid 'action' field"
    return data, None


def send_ipc_command(
    socket_path: Path,
    payload: Dict[str, Any],
    timeout: float = 0.35,
) -> Optional[Dict[str, Any]]:
    """Send a JSON command to a local Unix socket; return None if unreachable."""
    if not socket_path.exists():
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(socket_path))
            sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            raw = sock.recv(4096).decode("utf-8", errors="ignore").strip()
            if not raw:
                return {"ok": True}
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {"ok": False, "error": "invalid response"}
    except (OSError, json.JSONDecodeError) as exc:
        logger.debug("IPC send to %s failed: %s", socket_path.name, exc)
        return None


def detect_restart_required_changes(
    before: Dict[str, Any],
    after: Dict[str, Any],
) -> list[str]:
    """Return dotted setting names that changed and require a restart."""
    changed: list[str] = []
    for section, key in RESTART_REQUIRED_KEYS:
        old_val = before.get(section, {}).get(key) if isinstance(before.get(section), dict) else None
        new_val = after.get(section, {}).get(key) if isinstance(after.get(section), dict) else None
        if old_val != new_val:
            changed.append(f"{section}.{key}")
    return changed


def broadcast_settings_reload(
    targets: Optional[Iterable[Tuple[str, Path]]] = None,
    timeout: float = 0.35,
    force: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Broadcast ``{"action": "reload"}`` to running KaliOS components with debouncing."""
    global _LAST_RELOAD_TS
    now = time.monotonic()
    with _RELOAD_LOCK:
        if not force and (now - _LAST_RELOAD_TS) < _RELOAD_DEBOUNCE_S:
            return {"_meta": {"ok": True, "status": "debounced"}}
        _LAST_RELOAD_TS = now

    results: Dict[str, Dict[str, Any]] = {}
    for name, sock_path in (targets if targets is not None else LIVE_RELOAD_TARGETS):
        if not sock_path.exists():
            results[name] = {"ok": True, "status": "idle"}
            continue
        resp = send_ipc_command(sock_path, {"action": "reload"}, timeout=timeout)
        if resp is None:
            results[name] = {"ok": False, "status": "unreachable"}
        elif resp.get("ok"):
            results[name] = {"ok": True, "status": "reloaded"}
        else:
            results[name] = {"ok": False, "status": "error", "error": str(resp.get("error", ""))}
    return results


class UnixIPCServer:
    """Secure local AF_UNIX JSON command server (dir 0700, socket 0600)."""

    def __init__(
        self,
        socket_path: Path,
        handler: Callable[[str, Dict[str, Any]], Dict[str, Any]],
        max_bytes: int = 4096,
    ) -> None:
        self.socket_path = Path(socket_path)
        self._handler = handler
        self._max_bytes = max_bytes
        self._running = False
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.socket_path.parent, 0o700)
        except OSError as exc:
            logger.debug("Could not chmod runtime dir %s: %s", self.socket_path.parent, exc)
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError as exc:
                logger.warning("Could not remove stale socket %s: %s", self.socket_path, exc)
        self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._sock.bind(str(self.socket_path))
        os.chmod(self.socket_path, 0o600)
        self._sock.listen(4)
        self._sock.settimeout(0.5)
        self._running = True
        self._thread = threading.Thread(
            target=self._serve,
            daemon=True,
            name=f"ipc-{self.socket_path.stem}",
        )
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass

    def _serve(self) -> None:
        sock = self._sock
        if sock is None:
            return
        while self._running:
            try:
                conn, _ = sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                try:
                    raw = conn.recv(self._max_bytes).decode("utf-8", errors="ignore")
                    cmd, err = validate_ipc_message(raw)
                    if err is not None or cmd is None:
                        resp: Dict[str, Any] = {"ok": False, "error": err or "invalid request"}
                    else:
                        action = cmd["action"].strip().lower()
                        resp = self._handler(action, cmd)
                except (OSError, ValueError, TypeError, KeyError) as exc:
                    logger.warning("IPC handler error on %s: %s", self.socket_path.name, exc)
                    resp = {"ok": False, "error": str(exc)}
                try:
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                except OSError:
                    pass
