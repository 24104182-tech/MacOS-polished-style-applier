"""Safe D-Bus session connectivity helpers."""

from __future__ import annotations

import os


def has_session_bus() -> bool:
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        return False
    try:
        import dbus  # type: ignore
    except ImportError:
        return False
    try:
        dbus.SessionBus()
        return True
    except (dbus.DBusException, OSError):
        return False
