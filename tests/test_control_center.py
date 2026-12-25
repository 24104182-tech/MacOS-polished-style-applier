"""Tests for KaliOS Control Center controllers."""

from __future__ import annotations

import unittest

from control_center.audio import AudioController
from control_center.battery import BatteryController
from control_center.bluetooth import BluetoothController
from control_center.brightness import BrightnessController
from control_center.night_light import NightLightController
from control_center.notifications import NotificationCenter
from control_center.wifi import WifiController


class TestControlCenter(unittest.TestCase):
    def test_controllers_instantiate_gracefully(self) -> None:
        self.assertIsInstance(WifiController().is_enabled(), bool)
        self.assertIsInstance(BluetoothController().is_available(), bool)
        self.assertIsInstance(AudioController().read().available, bool)
        self.assertIsInstance(BrightnessController().read().percent, int)
        self.assertIn(NightLightController().backend, ("sct", "gammastep", "redshift", "xgamma", "none"))
        self.assertIsInstance(BatteryController().read().present, bool)

    def test_notification_center_history(self) -> None:
        nc = NotificationCenter(max_items=5)
        nc.add("Scan", "Complete")
        items = nc.list_items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "Scan")
        nc.clear()
        self.assertEqual(len(nc.list_items()), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
