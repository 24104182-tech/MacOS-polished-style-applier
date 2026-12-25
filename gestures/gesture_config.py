"""Validated configuration helpers for KaliOS three-finger gestures."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from core.config_manager import ConfigManager

GESTURE_ACTIONS = (
    "show-desktop",
    "task-view",
    "next-desktop",
    "prev-desktop",
    "control-center",
    "none",
)


@dataclass
class GestureSettings:
    enabled: bool = True
    backend: str = "auto"  # auto, touchegg, libinput-gestures, evdev, shortcuts
    swipe_down: str = "show-desktop"
    swipe_up: str = "task-view"
    swipe_left: str = "next-desktop"
    swipe_right: str = "prev-desktop"
    swipe_down_enabled: bool = True
    swipe_up_enabled: bool = True
    swipe_left_enabled: bool = True
    swipe_right_enabled: bool = True
    sensitivity: float = 1.0
    threshold_px: int = 120
    debounce_ms: int = 420

    @classmethod
    def from_config(cls, cfg: ConfigManager) -> "GestureSettings":
        return cls(
            enabled=bool(cfg.get("gestures", "enabled", True)),
            backend=str(cfg.get("gestures", "backend", "auto")),
            swipe_down=str(cfg.get("gestures", "swipe_down", "show-desktop")),
            swipe_up=str(cfg.get("gestures", "swipe_up", "task-view")),
            swipe_left=str(cfg.get("gestures", "swipe_left", "next-desktop")),
            swipe_right=str(cfg.get("gestures", "swipe_right", "prev-desktop")),
            swipe_down_enabled=bool(cfg.get("gestures", "swipe_down_enabled", True)),
            swipe_up_enabled=bool(cfg.get("gestures", "swipe_up_enabled", True)),
            swipe_left_enabled=bool(cfg.get("gestures", "swipe_left_enabled", True)),
            swipe_right_enabled=bool(cfg.get("gestures", "swipe_right_enabled", True)),
            sensitivity=float(cfg.get("gestures", "sensitivity", 1.0)),
            threshold_px=int(cfg.get("gestures", "threshold_px", 120)),
            debounce_ms=int(cfg.get("gestures", "debounce_ms", 420)),
        )

    def mapping(self) -> Dict[str, str]:
        return {
            "down": self.swipe_down if self.swipe_down_enabled else "none",
            "up": self.swipe_up if self.swipe_up_enabled else "none",
            "left": self.swipe_left if self.swipe_left_enabled else "none",
            "right": self.swipe_right if self.swipe_right_enabled else "none",
        }
