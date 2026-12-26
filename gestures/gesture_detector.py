"""Touchpad hardware detector and optional pure-evdev 3-finger swipe recognizer."""

from __future__ import annotations

import logging
import os
import re
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger("kalios.gesture_detector")


@dataclass
class TouchpadInfo:
    detected: bool = False
    name: str = ""
    event_path: str = ""
    supports_multitouch: bool = False
    readable: bool = False
    touchegg_installed: bool = False
    libinput_gestures_installed: bool = False
    evdev_python_installed: bool = False
    recommended_backend: str = "shortcuts"


def detect_touchpad() -> TouchpadInfo:
    """Detect touchpad hardware, multitouch EV/ABS capabilities, and available backends."""
    info = TouchpadInfo(
        touchegg_installed=shutil.which("touchegg") is not None,
        libinput_gestures_installed=shutil.which("libinput-gestures") is not None,
    )
    try:
        import evdev  # type: ignore  # noqa: F401
        info.evdev_python_installed = True
    except ImportError:
        info.evdev_python_installed = False

    dev_file = Path("/proc/bus/input/devices")
    if dev_file.is_file():
        blocks = dev_file.read_text(encoding="utf-8", errors="ignore").split("\n\n")
        for blk in blocks:
            if not re.search(r"touchpad|trackpad", blk, re.IGNORECASE):
                continue
            m_name = re.search(r'N:\s*Name="([^"]+)"', blk)
            m_evt = re.search(r"H:\s*Handlers=.*\b(event\d+)\b", blk)
            m_abs = re.search(r"B:\s*ABS=([0-9a-fA-F]+)", blk)
            info.detected = True
            info.name = m_name.group(1) if m_name else "Touchpad"
            if m_evt:
                ep = f"/dev/input/{m_evt.group(1)}"
                info.event_path = ep
                info.readable = os.access(ep, os.R_OK)
            if m_abs:
                # Non-trivial ABS bitmask indicates MT axes (ABS_MT_SLOT / POSITION_X/Y).
                info.supports_multitouch = len(m_abs.group(1)) >= 8
            break

    if info.touchegg_installed:
        info.recommended_backend = "touchegg"
    elif info.libinput_gestures_installed and info.readable:
        info.recommended_backend = "libinput-gestures"
    elif info.evdev_python_installed and info.readable and info.supports_multitouch:
        info.recommended_backend = "evdev"
    else:
        info.recommended_backend = "shortcuts"
    return info


class EvdevThreeFingerDetector:
    """Optional unprivileged evdev 3- and 4-finger swipe detector (requires python3-evdev + input group)."""

    def __init__(
        self,
        event_path: str,
        on_swipe: Callable[[str], None],
        threshold_ratio: float = 0.08,
        debounce_ms: int = 420,
        on_swipe_4: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.event_path = event_path
        self.on_swipe = on_swipe
        self.on_swipe_4 = on_swipe_4
        self.threshold_ratio = max(0.03, min(0.35, threshold_ratio))
        self.debounce_s = max(0.15, debounce_ms / 1000.0)
        self._running = False
        self._last_fire = 0.0

    def start(self) -> bool:
        try:
            import evdev  # type: ignore  # noqa: F401
        except ImportError:
            logger.info("python3-evdev not installed; skipping evdev gesture detector.")
            return False
        if not os.access(self.event_path, os.R_OK):
            logger.info("No read permission on %s; skipping evdev gesture detector.", self.event_path)
            return False
        self._running = True
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def stop(self) -> None:
        self._running = False

    def _run(self) -> None:
        import evdev  # type: ignore
        from evdev import ecodes  # type: ignore

        try:
            dev = evdev.InputDevice(self.event_path)
        except OSError as exc:
            logger.warning("Cannot open %s: %s", self.event_path, exc)
            return

        abs_x = dev.absinfo(ecodes.ABS_MT_POSITION_X)
        abs_y = dev.absinfo(ecodes.ABS_MT_POSITION_Y)
        thresh_x = max(80.0, (abs_x.max - abs_x.min) * self.threshold_ratio)
        thresh_y = max(80.0, (abs_y.max - abs_y.min) * self.threshold_ratio)

        slot = 0
        active_slots: dict[int, list[int]] = {}
        start_avg: Optional[tuple[float, float]] = None
        last_avg: Optional[tuple[float, float]] = None
        gesture_fingers = 0
        fired_in_gesture = False

        for ev in dev.read_loop():
            if not self._running:
                break
            if ev.type == ecodes.EV_ABS:
                if ev.code == ecodes.ABS_MT_SLOT:
                    slot = ev.value
                elif ev.code == ecodes.ABS_MT_TRACKING_ID:
                    if ev.value == -1:
                        active_slots.pop(slot, None)
                    else:
                        active_slots.setdefault(slot, [0, 0])
                elif ev.code == ecodes.ABS_MT_POSITION_X and slot in active_slots:
                    active_slots[slot][0] = ev.value
                elif ev.code == ecodes.ABS_MT_POSITION_Y and slot in active_slots:
                    active_slots[slot][1] = ev.value
            elif ev.type == ecodes.EV_SYN and ev.code == ecodes.SYN_REPORT:
                n = len(active_slots)
                if n in (3, 4) and (n == 3 or self.on_swipe_4 is not None):
                    if gesture_fingers != n:
                        # Reset origin whenever finger count transitions (avoids 3->4 misfires).
                        gesture_fingers = n
                        start_avg = None
                        fired_in_gesture = False
                    ax = sum(p[0] for p in active_slots.values()) / float(n)
                    ay = sum(p[1] for p in active_slots.values()) / float(n)
                    if start_avg is None:
                        start_avg = (ax, ay)
                        fired_in_gesture = False
                    last_avg = (ax, ay)
                    dx = last_avg[0] - start_avg[0]
                    dy = last_avg[1] - start_avg[1]
                    now = time.monotonic()
                    if not fired_in_gesture and (now - self._last_fire) >= self.debounce_s:
                        direction: Optional[str] = None
                        if abs(dy) > abs(dx) * 1.25 and abs(dy) >= thresh_y:
                            direction = "down" if dy > 0 else "up"
                        elif abs(dx) > abs(dy) * 1.25 and abs(dx) >= thresh_x:
                            direction = "right" if dx > 0 else "left"
                        if direction:
                            fired_in_gesture = True
                            self._last_fire = now
                            if n == 4 and self.on_swipe_4 is not None:
                                self.on_swipe_4(direction)
                            else:
                                self.on_swipe(direction)
                elif n < 3:
                    gesture_fingers = 0
                    start_avg = None
                    last_avg = None
                    fired_in_gesture = False
