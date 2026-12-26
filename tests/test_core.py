"""Unit and integration tests for KaliOS Sonoma Edition core & monitors."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from compositor.compatibility import (
    detect_picom_capabilities,
    generate_picom_config,
    validate_picom_config,
)
from core.autostart_manager import build_desktop_entry
from core.config_manager import ConfigManager, validate_config
from core.system_detector import detect_system, parse_os_release
from core.theme_manager import resolve_gtk_theme, resolve_icon_theme
from dock.plank_manager import generate_dockitems, install_plank_theme
from dynamic_island.animations import (
    AnimationEngine,
    ease_in_out_cubic,
    ease_out_back,
    ease_out_cubic,
)
from dynamic_island.audio_monitor import AudioMonitor
from dynamic_island.battery_monitor import BatteryMonitor
from dynamic_island.media_monitor import MediaMonitor
from dynamic_island.network_monitor import NetworkMonitor, format_speed
from dynamic_island.notifications import NotificationManager
from dynamic_island.system_monitor import SystemMonitor


class TestKaliOSCore(unittest.TestCase):
    def test_system_detection(self) -> None:
        rep = detect_system()
        self.assertTrue(rep.python_version.startswith("3."))
        self.assertIn(rep.gtk_py_version, ("3.0", "4.0"))
        self.assertTrue(rep.is_kali)
        self.assertTrue(rep.picom_installed)
        self.assertGreaterEqual(rep.picom_major, 12)
        self.assertTrue(rep.has_inter_font)

    def test_parse_os_release(self) -> None:
        data = parse_os_release()
        self.assertIn("NAME", data)

    def test_config_validation_and_corrupt_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "settings.json"
            cfg_path.write_text("{invalid json", encoding="utf-8")
            cm = ConfigManager(cfg_path)
            self.assertEqual(cm.get("dynamic_island", "width"), 420)
            self.assertTrue((Path(td) / "settings.json.corrupt").is_file())

            # Out-of-range clamping & invalid enum/hex fallback.
            bad = {
                "appearance": {"mode": "neon", "accent_color": "not-a-hex"},
                "dynamic_island": {"width": 9999, "opacity": 0.01},
                "effects": {"blur_strength": 99},
            }
            fixed, warns = validate_config(bad, cm.defaults)
            self.assertEqual(fixed["appearance"]["mode"], "dark")
            self.assertEqual(fixed["appearance"]["accent_color"], "#5B9BFF")
            self.assertEqual(fixed["dynamic_island"]["width"], 900)
            self.assertEqual(fixed["dynamic_island"]["opacity"], 0.25)
            self.assertEqual(fixed["effects"]["blur_strength"], 20)
            self.assertGreaterEqual(len(warns), 4)

            # Atomic save & reload round-trip.
            cm.set("dynamic_island", "top_margin", 18, autosave=True)
            cm2 = ConfigManager(cfg_path)
            self.assertEqual(cm2.get("dynamic_island", "top_margin"), 18)

    def test_config_legacy_migration_and_missing_file(self) -> None:
        import json
        # Missing file falls back cleanly to defaults.
        cm_miss = ConfigManager(Path("/nonexistent/kalios/missing_settings.json"))
        self.assertEqual(cm_miss.get("system", "overlay_idle_exit_s"), 180)
        self.assertEqual(cm_miss.get("dock", "hide_mode"), "autohide")
        # Legacy partial config preserves user preferences & fills missing sections.
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "settings.json"
            legacy = {
                "appearance": {"icon_theme_dark": "WhiteSur-dark", "font_size": 11},
                "dynamic_island": {"width": 440},
                "effects": {"blur_strength": 999},
                "system": {"overlay_idle_exit_s": 99999},
            }
            cfg_path.write_text(json.dumps(legacy), encoding="utf-8")
            cm = ConfigManager(cfg_path)
            self.assertEqual(cm.get("appearance", "icon_theme_dark"), "WhiteSur-dark")
            self.assertEqual(cm.get("appearance", "font_size"), 11)
            self.assertEqual(cm.get("dynamic_island", "width"), 440)
            self.assertEqual(cm.get("effects", "blur_strength"), 20)
            self.assertEqual(cm.get("system", "overlay_idle_exit_s"), 3600)
            self.assertIn("gestures", cm.data)
            self.assertIn("control_center", cm.data)

    def test_animation_cancel_helper(self) -> None:
        eng = AnimationEngine(enabled=False, speed=1.0)
        vals = []
        eng.animate("expand", 0.0, 1.0, 0.2, vals.append)
        eng.cancel("expand")
        self.assertFalse(eng.is_active("expand"))
        self.assertEqual(vals[-1], 1.0)

    def test_spawn_detached_and_launcher_fallback(self) -> None:
        import sys, time
        from core.process_manager import resolve_app_launcher_cmd, spawn_detached
        proc = spawn_detached([sys.executable, "-c", "pass"])
        self.assertIsNotNone(proc)
        time.sleep(0.25)
        self.assertIsNotNone(proc.poll())  # reaped cleanly, zero zombie
        cmd = resolve_app_launcher_cmd()
        self.assertTrue(isinstance(cmd, list) and len(cmd) >= 1)

    def test_shortcuts_dialog_and_accent_mode(self) -> None:
        import settings_app.shortcuts_dialog as sd
        self.assertGreaterEqual(len(sd.SHORTCUT_GROUPS), 3)
        cm = ConfigManager(Path("/nonexistent/kalios/accent_check.json"))
        self.assertEqual(cm.get("control_center", "accent_mode"), "amber")

    def test_picom_compatibility_and_generation(self) -> None:
        caps = detect_picom_capabilities(is_vm_or_sw=False)
        self.assertTrue(caps.installed)
        self.assertTrue(caps.supports_rules)
        self.assertTrue(caps.supports_dual_kawase)
        self.assertTrue(caps.supports_corner_radius)

        cm = ConfigManager(Path("/nonexistent/settings.json"))
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "picom.conf"
            generate_picom_config(cm.data, caps, output_path=out)
            txt = out.read_text(encoding="utf-8")
            self.assertIn("rules:", txt)
            self.assertIn("dual_kawase", txt)
            ok, _ = validate_picom_config(out)
            self.assertTrue(ok)

    def test_static_picom_configs_exist_and_parse(self) -> None:
        root = Path(__file__).resolve().parent.parent
        for name in ("picom.conf", "picom-xrender.conf"):
            ok, msg = validate_picom_config(root / "compositor" / name)
            self.assertTrue(ok, msg)

    def test_theme_fallback_resolution(self) -> None:
        cm = ConfigManager(Path("/nonexistent/settings.json"))
        gtk = resolve_gtk_theme(cm.data)
        icons = resolve_icon_theme(cm.data)
        self.assertTrue(bool(gtk))
        self.assertTrue(bool(icons))

    def test_autostart_desktop_entry(self) -> None:
        content = build_desktop_entry()
        self.assertIn("[Desktop Entry]", content)
        self.assertIn("OnlyShowIn=XFCE;", content)
        self.assertIn("start.sh", content)

    def test_monitors_graceful(self) -> None:
        s = SystemMonitor().read()
        self.assertGreaterEqual(s.cpu_cores, 1)
        self.assertGreater(s.ram_total_gb, 0.0)
        self.assertEqual(len(s.cpu_history), 36)

        n = NetworkMonitor().read()
        self.assertIsInstance(n.connected, bool)
        self.assertIn("KB/s", format_speed(2048))

        b = BatteryMonitor().read()
        self.assertIsInstance(b.present, bool)

        a = AudioMonitor().read()
        self.assertIsInstance(a.available, bool)

        m = MediaMonitor().read()
        self.assertIsInstance(m.available, bool)

    def test_notifications_queue_and_replace(self) -> None:
        nm = NotificationManager(default_duration_ms=2000)
        nm.push("First", "Hello", "info")
        cur = nm.current()
        self.assertIsNotNone(cur)
        self.assertEqual(cur.title, "First")
        # Audio replaces immediately.
        nm.push("Vol", "50%", "audio")
        nm.dismiss()
        cur2 = nm.current()
        self.assertEqual(cur2.title, "Vol")
        nm.push("Vol", "70%", "audio")
        self.assertEqual(nm.current().body, "70%")

    def test_animations_easing_and_disabled_mode(self) -> None:
        self.assertAlmostEqual(ease_out_cubic(0.0), 0.0)
        self.assertAlmostEqual(ease_out_cubic(1.0), 1.0)
        self.assertAlmostEqual(ease_in_out_cubic(1.0), 1.0)
        self.assertGreater(ease_out_back(0.65), 0.9)

        vals = []
        eng = AnimationEngine(enabled=False)
        eng.animate("x", 0.0, 1.0, 0.3, vals.append)
        self.assertEqual(vals, [1.0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
