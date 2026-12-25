"""Process lifecycle manager (PID files, singleton checks, graceful stop, IPC client)."""

from __future__ import annotations

import json
import logging
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core import IPC_SOCKET_PATH, PROJECT_ROOT, RUNTIME_DIR

logger = logging.getLogger(__name__)


def _ensure_runtime_dir() -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(RUNTIME_DIR, 0o700)
    except OSError:
        pass


def pid_file(name: str) -> Path:
    _ensure_runtime_dir()
    return RUNTIME_DIR / f"{name}.pid"


def read_pid(name: str) -> Optional[int]:
    pf = pid_file(name)
    if not pf.is_file():
        return None
    try:
        pid = int(pf.read_text(encoding="utf-8").strip())
        return pid if pid > 1 else None
    except (OSError, ValueError):
        return None


def is_pid_running(pid: Optional[int]) -> bool:
    if not pid or pid <= 1:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def is_running(name: str, exclude_self: bool = False) -> bool:
    pid = read_pid(name)
    if exclude_self and pid == os.getpid():
        return False
    if is_pid_running(pid):
        return True
    # Clean stale PID file.
    pf = pid_file(name)
    if pf.exists():
        try:
            pf.unlink()
        except OSError:
            pass
    return False


def write_pid(name: str, pid: Optional[int] = None) -> Path:
    pf = pid_file(name)
    target = pid if pid is not None else os.getpid()
    pf.write_text(f"{target}\n", encoding="utf-8")
    return pf


def remove_pid(name: str) -> None:
    pf = pid_file(name)
    if pf.exists():
        try:
            pf.unlink()
        except OSError:
            pass


def stop_process(name: str, timeout: float = 3.0) -> bool:
    """Gracefully terminate a managed process by PID file."""
    pid = read_pid(name)
    if not is_pid_running(pid):
        remove_pid(name)
        return True
    assert pid is not None
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        remove_pid(name)
        return True
    except OSError as exc:
        logger.warning("Failed SIGTERM on %s (%d): %s", name, pid, exc)
        return False

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not is_pid_running(pid):
            remove_pid(name)
            return True
        time.sleep(0.1)

    try:
        os.kill(pid, signal.SIGKILL)
        time.sleep(0.15)
    except OSError:
        pass
    remove_pid(name)
    return not is_pid_running(pid)


def spawn_module(name: str, module_path: str, extra_args: Optional[list[str]] = None) -> Optional[int]:
    """Launch a KaliOS Python module detached in its own session."""
    if is_running(name):
        return read_pid(name)
    _ensure_runtime_dir()
    log_path = RUNTIME_DIR / f"{name}.log"
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{PROJECT_ROOT}:{existing_pp}" if existing_pp else str(PROJECT_ROOT)
    cmd = [sys.executable, "-m", module_path] + (extra_args or [])
    try:
        with open(log_path, "a", encoding="utf-8") as log_fh:
            proc = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT),
                env=env,
                stdout=log_fh,
                stderr=log_fh,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        write_pid(name, proc.pid)
        return proc.pid
    except OSError as exc:
        logger.error("Failed to launch %s (%s): %s", name, module_path, exc)
        return None


def spawn_detached(
    cmd: list[str],
    cwd: Optional[str | Path] = None,
    env: Optional[Dict[str, str]] = None,
) -> Optional[subprocess.Popen[bytes]]:
    """Launch a command detached (no shell=True) and reap it asynchronously to prevent zombies."""
    import threading
    if not cmd:
        return None
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        threading.Thread(target=proc.wait, daemon=True).start()
        return proc
    except OSError as exc:
        logger.warning("Failed spawning %s: %s", cmd, exc)
        return None


def resolve_app_launcher_cmd() -> list[str]:
    """Use Whisker Menu when xfce4-panel is active; fall back to standalone xfce4-appfinder."""
    import shutil
    panel_up = (
        shutil.which("pgrep") is not None
        and subprocess.run(["pgrep", "-x", "xfce4-panel"], stdout=subprocess.DEVNULL, check=False).returncode == 0
    )
    if panel_up and shutil.which("xfce4-popup-whiskermenu"):
        return ["xfce4-popup-whiskermenu"]
    if shutil.which("xfce4-appfinder"):
        return ["xfce4-appfinder"]
    return ["xfce4-popup-whiskermenu"]


def send_ipc(command: Dict[str, Any], socket_path: Path = IPC_SOCKET_PATH, timeout: float = 1.5) -> Optional[Dict[str, Any]]:
    """Send a JSON command to the running Dynamic Island Unix socket."""
    if not socket_path.exists():
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(socket_path))
            sock.sendall((json.dumps(command) + "\n").encode("utf-8"))
            chunks = []
            while True:
                data = sock.recv(4096)
                if not data:
                    break
                chunks.append(data)
                if b"\n" in data:
                    break
            raw = b"".join(chunks).decode("utf-8", errors="ignore").strip()
            return json.loads(raw) if raw else {"ok": True}
    except (OSError, json.JSONDecodeError):
        return None
