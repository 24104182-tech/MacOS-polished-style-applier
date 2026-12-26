"""Ultra-lightweight pure-Python evdev 3-finger gesture daemon (~14 MB RSS, zero GTK imports).

Dispatches swipe actions via lightweight subprocess calls so GTK/Wnck libraries
are NEVER pinned inside the long-lived background listener process.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from core import GESTURE_SOCKET_PATH, PROJECT_ROOT
from core.config_manager import ConfigManager
from core.ipc import UnixIPCServer
from core.logging_config import configure_logging
from core.process_manager import is_running, remove_pid, write_pid
from gestures.gesture_config import GestureSettings
from gestures.gesture_detector import EvdevThreeFingerDetector, detect_touchpad

logger = logging.getLogger("kalios.evdev_daemon")


def _spawn_action(action: str) -> None:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{PROJECT_ROOT}:{existing}" if existing else str(PROJECT_ROOT)
    proc = subprocess.Popen(
        [sys.executable, "-m", "gestures.gesture_manager", "--action", action],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    # Reap child asynchronously so repeated 3-finger swipes never accumulate zombie processes.
    threading.Thread(target=proc.wait, daemon=True).start()


def main() -> int:
    cfg = ConfigManager()
    configure_logging("evdev_daemon", cfg.get("system", "log_level", "INFO"))
    if is_running("gesture_daemon", exclude_self=True):
        return 0
    gs = GestureSettings.from_config(cfg)
    if not gs.enabled:
        return 0
    tp = detect_touchpad()
    if not tp.detected or not tp.event_path:
        logger.info("No touchpad detected; exiting.")
        return 1

    write_pid("gesture_daemon")
    stop_flag = {"stop": False}
    last_cfg_read = 0.0
    cached_mapping = gs.mapping()
    cached_enabled = gs.enabled

    def _on_swipe(direction: str) -> None:
        nonlocal last_cfg_read, cached_mapping, cached_enabled
        now = time.monotonic()
        if (now - last_cfg_read) > 5.0:
            cfg.load()
            fresh = GestureSettings.from_config(cfg)
            cached_mapping = fresh.mapping()
            cached_enabled = fresh.enabled
            last_cfg_read = now
        if not cached_enabled:
            return
        act = cached_mapping.get(direction, "none")
        if act != "none":
            logger.info("3-finger swipe %s -> %s", direction, act)
            _spawn_action(act)

    def _on_swipe_4(direction: str) -> None:
        if not cached_enabled:
            return
        four_map = {
            "up": "task-view",
            "down": "app-expose",
            "left": "next-desktop",
            "right": "prev-desktop",
        }
        act = four_map.get(direction, "none")
        if act != "none":
            logger.info("4-finger swipe %s -> %s", direction, act)
            _spawn_action(act)

    ratio = max(0.04, min(0.22, 0.085 / max(0.4, gs.sensitivity)))
    detector = EvdevThreeFingerDetector(
        event_path=tp.event_path,
        on_swipe=_on_swipe,
        on_swipe_4=_on_swipe_4,
        threshold_ratio=ratio,
        debounce_ms=gs.debounce_ms,
    )
    if not detector.start():
        remove_pid("gesture_daemon")
        return 1

    def _reload_gestures() -> dict:
        nonlocal cached_mapping, cached_enabled, last_cfg_read
        cfg.load()
        fresh = GestureSettings.from_config(cfg)
        cached_mapping = fresh.mapping()
        cached_enabled = fresh.enabled
        detector.threshold_ratio = max(0.04, min(0.22, 0.085 / max(0.4, fresh.sensitivity)))
        detector.debounce_ms = fresh.debounce_ms
        last_cfg_read = time.monotonic()
        logger.info("Reloaded gesture config live (enabled=%s, debounce=%dms)", fresh.enabled, fresh.debounce_ms)
        return {"ok": True, "enabled": cached_enabled}

    def _dispatch(action: str, _cmd: dict) -> dict:
        if action == "reload":
            return _reload_gestures()
        if action == "status":
            return {"ok": True, "enabled": cached_enabled, "device": tp.event_path}
        if action == "quit":
            stop_flag["stop"] = True
            detector.stop()
            return {"ok": True}
        return {"ok": False, "error": f"unknown action: {action}"}

    ipc = UnixIPCServer(GESTURE_SOCKET_PATH, _dispatch, max_bytes=1024)
    ipc.start()

    def _handle(_sig, _frame) -> None:
        stop_flag["stop"] = True
        detector.stop()

    signal.signal(signal.SIGTERM, _handle)
    signal.signal(signal.SIGINT, _handle)
    try:
        while not stop_flag["stop"]:
            time.sleep(0.5)
    finally:
        ipc.stop()
        detector.stop()
        remove_pid("gesture_daemon")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
