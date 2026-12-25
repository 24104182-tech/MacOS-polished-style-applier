"""System integration tests across gestures, Task View, Control Center, and config."""

from __future__ import annotations

import unittest
from pathlib import Path

from core.config_manager import ConfigManager
from integration.xfce import build_shortcut_map


class TestSystemIntegration(unittest.TestCase):
    def test_config_sections_present(self) -> None:
        cm = ConfigManager(Path("/nonexistent/settings.json"))
        for sec in ("gestures", "task_view", "control_center", "cursor"):
            self.assertIn(sec, cm.data)

    def test_xfce_shortcut_map(self) -> None:
        smap = build_shortcut_map()
        self.assertIn("/commands/custom/<Super>Tab", smap)
        self.assertIn("/commands/custom/<Super>d", smap)
        self.assertIn("/commands/custom/<Super>a", smap)
        self.assertIn("/commands/custom/<Control><Alt>Right", smap)
        self.assertIn("/commands/custom/<Control><Alt>Left", smap)


if __name__ == "__main__":
    unittest.main(verbosity=2)
