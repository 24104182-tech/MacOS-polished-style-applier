"""Lightweight notification history cache without duplicating xfce4-notifyd."""

from __future__ import annotations

import shutil
import subprocess
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Deque, List


@dataclass
class CCNotification:
    title: str
    body: str
    timestamp: str


class NotificationCenter:
    def __init__(self, max_items: int = 20) -> None:
        self._items: Deque[CCNotification] = deque(maxlen=max_items)

    def add(self, title: str, body: str = "") -> None:
        self._items.appendleft(
            CCNotification(title=title, body=body, timestamp=datetime.now().strftime("%-I:%M %p"))
        )

    def list_items(self) -> List[CCNotification]:
        return list(self._items)

    def clear(self) -> None:
        self._items.clear()

    @staticmethod
    def daemon_running() -> bool:
        if not shutil.which("pgrep"):
            return False
        for name in ("xfce4-notifyd", "dunst", "mako"):
            if subprocess.run(["pgrep", "-x", name], stdout=subprocess.DEVNULL, check=False).returncode == 0:
                return True
        return False
