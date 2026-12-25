"""Low-CPU GLib-driven animation engine with spring/bezier easing and instant fallback."""

from __future__ import annotations

import math
import time
from typing import Callable, Dict, Optional

try:
    from gi.repository import GLib  # type: ignore
except (ImportError, ValueError):
    GLib = None


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_out_quint(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 5


def ease_out_back(t: float, overshoot: float = 1.12) -> float:
    """Subtle macOS-like spring overshoot for Dynamic Island expansion."""
    t = max(0.0, min(1.0, t))
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + overshoot * ((t - 1.0) ** 2)


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def clamp01(val: float) -> float:
    return max(0.0, min(1.0, val))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


class _Tween:
    __slots__ = ("start", "end", "duration", "start_time", "easing", "on_update", "on_done")

    def __init__(
        self,
        start: float,
        end: float,
        duration: float,
        easing: Callable[[float], float],
        on_update: Callable[[float], None],
        on_done: Optional[Callable[[], None]] = None,
    ) -> None:
        self.start = start
        self.end = end
        self.duration = max(0.001, duration)
        self.start_time = time.monotonic()
        self.easing = easing
        self.on_update = on_update
        self.on_done = on_done


class AnimationEngine:
    """Runs active property tweens on a single 60Hz GLib timer; sleeps completely when idle."""

    def __init__(self, enabled: bool = True, speed: float = 1.0, fps: int = 60) -> None:
        self.enabled = enabled
        self.speed = max(0.25, min(3.0, speed))
        self.interval_ms = max(12, int(round(1000 / max(15, fps))))
        self._tweens: Dict[str, _Tween] = {}
        self._source_id: Optional[int] = None

    def animate(
        self,
        name: str,
        start: float,
        end: float,
        duration_s: float,
        on_update: Callable[[float], None],
        easing: Callable[[float], float] = ease_out_cubic,
        on_done: Optional[Callable[[], None]] = None,
    ) -> None:
        if not self.enabled or GLib is None or duration_s <= 0.01 or math.isclose(start, end, abs_tol=1e-4):
            self._tweens.pop(name, None)
            on_update(end)
            if on_done:
                on_done()
            return
        scaled = duration_s / self.speed
        self._tweens[name] = _Tween(start, end, scaled, easing, on_update, on_done)
        if self._source_id is None:
            self._source_id = GLib.timeout_add(self.interval_ms, self._tick)

    def cancel(self, name: str) -> None:
        self._tweens.pop(name, None)
        if not self._tweens and self._source_id is not None and GLib is not None:
            GLib.source_remove(self._source_id)
            self._source_id = None

    def stop_all(self) -> None:
        self._tweens.clear()
        if self._source_id is not None and GLib is not None:
            GLib.source_remove(self._source_id)
            self._source_id = None

    def is_active(self, name: Optional[str] = None) -> bool:
        return (name in self._tweens) if name else bool(self._tweens)

    def _tick(self) -> bool:
        now = time.monotonic()
        finished: list[tuple[str, _Tween]] = []
        for name, tw in list(self._tweens.items()):
            raw_t = clamp01((now - tw.start_time) / tw.duration)
            eased = tw.easing(raw_t)
            tw.on_update(lerp(tw.start, tw.end, eased))
            if raw_t >= 1.0:
                finished.append((name, tw))
        for name, tw in finished:
            if self._tweens.get(name) is tw:
                self._tweens.pop(name, None)
                if tw.on_done:
                    tw.on_done()
        if not self._tweens:
            self._source_id = None
            return False
        return True
