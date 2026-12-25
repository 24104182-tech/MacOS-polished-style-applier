"""Transient Dynamic Island notification queue and event watcher."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Optional


@dataclass
class IslandNotification:
    title: str
    body: str = ""
    kind: str = "info"  # info, battery, audio, network, media, warning
    icon: str = "bell"
    duration_ms: int = 3200
    created_at: float = 0.0
    progress: Optional[float] = None  # 0.0 - 1.0 optional bar (e.g. volume/battery)


class NotificationManager:
    """Manages queued pill notifications with deduplication and clean expiry."""

    def __init__(self, default_duration_ms: int = 3200) -> None:
        self.default_duration_ms = max(1000, default_duration_ms)
        self._queue: Deque[IslandNotification] = deque(maxlen=12)
        self._active: Optional[IslandNotification] = None
        self._active_until: float = 0.0

    def push(
        self,
        title: str,
        body: str = "",
        kind: str = "info",
        icon: str = "bell",
        duration_ms: Optional[int] = None,
        progress: Optional[float] = None,
    ) -> IslandNotification:
        dur = duration_ms if duration_ms is not None else self.default_duration_ms
        notif = IslandNotification(
            title=title[:80],
            body=body[:120],
            kind=kind,
            icon=icon,
            duration_ms=max(1000, dur),
            created_at=time.monotonic(),
            progress=progress,
        )
        # Replace immediately if same transient kind (e.g. volume slider spam).
        if self._active is not None and self._active.kind == kind and kind in ("audio", "brightness"):
            self._active = notif
            self._active_until = notif.created_at + notif.duration_ms / 1000.0
            return notif
        self._queue.append(notif)
        return notif

    def current(self) -> Optional[IslandNotification]:
        now = time.monotonic()
        if self._active is not None and now < self._active_until:
            return self._active
        self._active = None
        if self._queue:
            self._active = self._queue.popleft()
            self._active_until = now + self._active.duration_ms / 1000.0
            return self._active
        return None

    def dismiss(self) -> None:
        self._active = None
        self._active_until = 0.0

    def clear(self) -> None:
        self._active = None
        self._active_until = 0.0
        self._queue.clear()

    def remaining_ratio(self) -> float:
        if self._active is None:
            return 0.0
        now = time.monotonic()
        total = max(0.001, self._active.duration_ms / 1000.0)
        return max(0.0, min(1.0, (self._active_until - now) / total))
