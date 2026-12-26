"""Tests for Post-Release Phase 2 refactoring, logging, unified IPC, and live settings sync."""

from __future__ import annotations

import json
import logging
import stat
import tempfile
import unittest
from pathlib import Path

from core import DEFAULT_CONFIG_PATH, PROJECT_SETTINGS_PATH
from core.config_manager import ConfigManager, validate_config
from core.ipc import (
    UnixIPCServer,
    broadcast_settings_reload,
    detect_restart_required_changes,
    send_ipc_command,
    validate_ipc_message,
)
from core.logging_config import DEFAULT_LOG_FORMAT, configure_logging, resolve_log_level


class TestPostReleasePhase2(unittest.TestCase):
    def test_refactored_module_imports(self) -> None:
        import control_center.backends as cc_backends
        import control_center.drawers as cc_drawers
        import control_center.theme as cc_theme
        import dock.apps as dock_apps
        import dock.renderer as dock_renderer
        import dynamic_island.actions as di_actions
        import dynamic_island.geometry as di_geo
        import dynamic_island.main as di_main
        import dynamic_island.renderer as di_renderer

        self.assertTrue(callable(di_main.main))

        self.assertTrue(callable(di_geo.compute_pill_size))
        self.assertTrue(callable(di_renderer.draw_collapsed))
        self.assertTrue(callable(di_actions.toggle_wifi_radio))
        self.assertTrue(callable(cc_backends.load_local_album_art))
        self.assertTrue(callable(cc_theme.build_accent_css))
        self.assertTrue(callable(cc_drawers.render_notifications_drawer))
        self.assertTrue(callable(dock_apps.discover_dock_items))
        self.assertTrue(callable(dock_renderer.render_dock))

    def test_local_album_art_rejects_remote_urls(self) -> None:
        from control_center.backends import load_local_album_art

        self.assertIsNone(load_local_album_art("https://example.com/cover.jpg"))
        self.assertIsNone(load_local_album_art("http://example.com/cover.jpg"))
        self.assertIsNone(load_local_album_art("file:///nonexistent/path/art.png"))

    def test_control_center_accent_css(self) -> None:
        from control_center.theme import build_accent_css

        amber = build_accent_css("amber", "#33AAFF")
        self.assertIn("#F5A14B", amber)
        wp = build_accent_css("wallpaper", "#33AAFF")
        self.assertIn("#33AAFF", wp)

    def test_validate_ipc_message_rejects_malformed_inputs(self) -> None:
        for bad in ("", "   ", "{bad", "[1,2,3]", "{}", '{"action": 123}', '{"action": "  "}'):
            cmd, err = validate_ipc_message(bad)
            self.assertIsNone(cmd, f"expected rejection for {bad!r}")
            self.assertIsNotNone(err)
        cmd, err = validate_ipc_message('{"action": "reload", "x": 1}')
        self.assertIsNone(err)
        self.assertEqual(cmd["action"], "reload")

    def test_unix_ipc_server_roundtrip_permissions_and_malformed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sock_path = Path(tmp) / "test.sock"
            seen: list[str] = []

            def handler(action: str, _cmd: dict) -> dict:
                seen.append(action)
                if action == "reload":
                    return {"ok": True, "reloaded": True}
                return {"ok": False, "error": f"unknown action: {action}"}

            srv = UnixIPCServer(sock_path, handler)
            srv.start()
            try:
                mode = stat.S_IMODE(sock_path.stat().st_mode)
                self.assertEqual(mode, 0o600)
                resp = send_ipc_command(sock_path, {"action": "reload"})
                self.assertEqual(resp, {"ok": True, "reloaded": True})
                unk = send_ipc_command(sock_path, {"action": "bogus"})
                self.assertFalse(unk["ok"])

                # Send raw malformed JSON directly.
                import socket

                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as cli:
                    cli.connect(str(sock_path))
                    cli.sendall(b"{broken-json")
                    raw = cli.recv(1024).decode("utf-8")
                parsed = json.loads(raw)
                self.assertFalse(parsed["ok"])
                self.assertIn("malformed", parsed["error"])

                # Test broadcast + debounce + idle target handling.
                missing = Path(tmp) / "missing.sock"
                res1 = broadcast_settings_reload([("live", sock_path), ("idle", missing)], force=True)
                self.assertEqual(res1["live"]["status"], "reloaded")
                self.assertEqual(res1["idle"]["status"], "idle")
                res2 = broadcast_settings_reload([("live", sock_path)], force=False)
                self.assertEqual(res2.get("_meta", {}).get("status"), "debounced")
            finally:
                srv.stop()
            self.assertFalse(sock_path.exists())

    def test_restart_required_change_detection(self) -> None:
        base = {"effects": {"profile": "balanced"}, "dock": {"use_liquid_dock": True, "icon_size": 48}}
        live_only = {"effects": {"profile": "balanced"}, "dock": {"use_liquid_dock": True, "icon_size": 52}}
        restart_needed = {"effects": {"profile": "premium"}, "dock": {"use_liquid_dock": False, "icon_size": 52}}
        self.assertEqual(detect_restart_required_changes(base, live_only), [])
        changed = detect_restart_required_changes(base, restart_needed)
        self.assertIn("effects.profile", changed)
        self.assertIn("dock.use_liquid_dock", changed)

    def test_config_schema_consistency_and_critical_level(self) -> None:
        defaults = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
        repo_cfg = json.loads(PROJECT_SETTINGS_PATH.read_text(encoding="utf-8"))
        self.assertIn("use_liquid_dock", defaults["dock"])
        self.assertIn("use_liquid_dock", repo_cfg["dock"])
        merged, warns = validate_config({"system": {"log_level": "CRITICAL"}}, defaults)
        self.assertEqual(merged["system"]["log_level"], "CRITICAL")
        self.assertEqual(warns, [])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "settings.json"
            p.write_text("{corrupt", encoding="utf-8")
            cm = ConfigManager(p)
            self.assertEqual(cm.get("control_center", "accent_mode"), "amber")
            self.assertTrue(p.with_suffix(".json.corrupt").is_file())

    def test_structured_logging_idempotent_and_levels(self) -> None:
        self.assertEqual(resolve_log_level("critical"), logging.CRITICAL)
        self.assertEqual(resolve_log_level("invalid-level"), logging.INFO)
        root = logging.getLogger()
        orig_level = root.level
        try:
            count_before = len(root.handlers)
            log1 = configure_logging("test_comp", "DEBUG")
            count_after_1 = len(root.handlers)
            log2 = configure_logging("kalios.test_comp", "WARNING")
            count_after_2 = len(root.handlers)
            self.assertEqual(log1.name, "kalios.test_comp")
            self.assertEqual(log2.name, "kalios.test_comp")
            self.assertEqual(count_after_1, count_after_2)
            self.assertGreaterEqual(count_after_1, min(1, count_before + 1))
            self.assertEqual(root.level, logging.WARNING)
            for h in root.handlers:
                self.assertEqual(h.formatter._fmt, DEFAULT_LOG_FORMAT)
        finally:
            root.setLevel(orig_level)


if __name__ == "__main__":
    unittest.main()
