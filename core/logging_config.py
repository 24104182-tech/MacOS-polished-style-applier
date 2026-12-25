"""Consistent structured logging setup for all KaliOS Sonoma Edition components."""

from __future__ import annotations

import logging
import sys
from typing import Optional

DEFAULT_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
VALID_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def resolve_log_level(level: Optional[str]) -> int:
    name = str(level or "INFO").strip().upper()
    if name not in VALID_LEVELS:
        name = "INFO"
    return getattr(logging, name, logging.INFO)


def configure_logging(component: str, level: Optional[str] = "INFO") -> logging.Logger:
    """Configure a consistent stderr logger without duplicating handlers or noisy loops.

    Daemons launched via ``core.process_manager.spawn_module()`` already redirect
    stdout/stderr to ``/run/user/<uid>/kalios-sonoma/<component>.log``, so logging
    to stderr keeps a single authoritative file with zero duplicate writes.
    """
    resolved = resolve_log_level(level)
    root = logging.getLogger()
    formatter = logging.Formatter(DEFAULT_LOG_FORMAT)

    if not root.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(formatter)
        root.addHandler(handler)
    else:
        for h in root.handlers:
            h.setFormatter(formatter)

    root.setLevel(resolved)
    return logging.getLogger(component if component.startswith("kalios.") else f"kalios.{component}")
