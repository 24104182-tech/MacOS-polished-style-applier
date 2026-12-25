"""Tests for the KaliOS three-finger gesture engine."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gestures.gesture_config import GestureSettings
from gestures.gesture_detector import detect_touchpad
from gestures.gesture_manager import (
    generate_libinput_gestures_config,
    generate_touchegg_config,
)


class TestGestures(unittest.TestCase):
    def test_touchpad_detection(self) -> None:
        tp = detect_touchpad()
        self.assertIsInstance(tp.detected, bool)
        self.assertIn(tp.recommended_backend, ("touchegg", "libinput-gestures", "evdev", "shortcuts"))

    def test_four_finger_callback_supported(self) -> None:
        from gestures.gesture_detector import EvdevThreeFingerDetector
        seen4 = []
        det = EvdevThreeFingerDetector("/dev/null", lambda _d: None, on_swipe_4=seen4.append)
        self.assertIsNotNone(det.on_swipe_4)

    def test_gesture_config_generation(self) -> None:
        gs = GestureSettings()
        self.assertEqual(gs.mapping()["down"], "show-desktop")
        self.assertEqual(gs.mapping()["up"], "task-view")
        self.assertEqual(gs.mapping()["left"], "next-desktop")
        self.assertEqual(gs.mapping()["right"], "prev-desktop")
        with tempfile.TemporaryDirectory() as td:
            tx = Path(td) / "touchegg.conf"
            generate_touchegg_config(gs, tx)
            xml = tx.read_text(encoding="utf-8")
            self.assertIn('fingers="3"', xml)
            self.assertIn("show-desktop", xml)
            self.assertIn("task-view", xml)

            lg = Path(td) / "libinput-gestures.conf"
            generate_libinput_gestures_config(gs, lg)
            txt = lg.read_text(encoding="utf-8")
            self.assertIn("gesture swipe down 3", txt)
            self.assertIn("gesture swipe up 3", txt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
