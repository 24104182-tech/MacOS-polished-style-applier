"""Battery status wrapper reusing dynamic_island.battery_monitor."""

from __future__ import annotations

from dynamic_island.battery_monitor import BatteryMonitor, BatteryStats


class BatteryController(BatteryMonitor):
    pass


__all__ = ["BatteryController", "BatteryStats"]
