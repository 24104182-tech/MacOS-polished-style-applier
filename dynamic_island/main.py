"""Dynamic Island standalone daemon entrypoint with Unix socket IPC."""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import socket
import sys
import threading
from pathlib import Path
from typing import Any, Dict

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from core import IPC_SOCKET_PATH, RUNTIME_DIR
from core.config_manager import ConfigManager
from core.process_manager import is_running, remove_pid, write_pid
from core.wallpaper_palette import WallpaperThemeWatcher
from dynamic_island.ui import DynamicIslandWindow

logger = logging.getLogger("kalios.dynamic_island")


class IPCServer:
    """Lightweight local Unix domain socket server (mode 0600) for safe IPC."""

    def __init__(self, socket_path: Path, window: DynamicIslandWindow) -> None:
        self.socket_path = socket_path
        self.window = window
        self._running = True
        self._sock: socket.socket | None = None
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def start(self) -> None:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.socket_path.parent, 0o700)
        except OSError:
            pass
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass
        self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._sock.bind(str(self.socket_path))
        os.chmod(self.socket_path, 0o600)
        self._sock.listen(4)
        self._sock.settimeout(0.5)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass

    def _serve(self) -> None:
        assert self._sock is not None
        while self._running:
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                try:
                    raw = conn.recv(4096).decode("utf-8", errors="ignore").strip()
                    cmd = json.loads(raw) if raw else {}
                    resp = self._dispatch(cmd)
                except Exception as exc:
                    resp = {"ok": False, "error": str(exc)}
                try:
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                except OSError:
                    pass

    def _dispatch(self, cmd: Dict[str, Any]) -> Dict[str, Any]:
        action = str(cmd.get("action", "")).lower()
        if action == "status":
            return self.window.get_status()
        if action == "expand":
            GLib.idle_add(self.window.set_expanded, True, cmd.get("tab"), priority=GLib.PRIORITY_DEFAULT)
            return {"ok": True, "expanded": True}
        if action == "collapse":
            GLib.idle_add(self.window.set_expanded, False, None, priority=GLib.PRIORITY_DEFAULT)
            return {"ok": True, "expanded": False}
        if action == "toggle":
            GLib.idle_add(self.window.toggle_expanded, priority=GLib.PRIORITY_DEFAULT)
            return {"ok": True}
        if action == "tab":
            tab = str(cmd.get("tab", "overview"))
            GLib.idle_add(self.window.set_expanded, True, tab, priority=GLib.PRIORITY_DEFAULT)
            return {"ok": True, "tab": tab}
        if action == "notify":
            title = str(cmd.get("title", "KaliOS"))
            body = str(cmd.get("body", ""))
            kind = str(cmd.get("kind", "info"))
            dur = cmd.get("duration_ms")
            prog = cmd.get("progress")
            GLib.idle_add(self.window.push_notification, title, body, kind, dur, prog)
            return {"ok": True}
        if action == "reload":
            GLib.idle_add(self.window.reload_config)
            return {"ok": True}
        if action == "sync_show":
            GLib.idle_add(self.window.sync_show)
            return {"ok": True}
        if action == "sync_hide":
            GLib.idle_add(self.window.sync_hide)
            return {"ok": True}
        if action == "quit":
            GLib.idle_add(Gtk.main_quit)
            return {"ok": True}
        return {"ok": False, "error": f"unknown action: {action}"}


def main() -> int:
    parser = argparse.ArgumentParser(description="KaliOS Sonoma Edition Dynamic Island")
    parser.add_argument("--config", type=str, default=None, help="Path to JSON config file")
    parser.add_argument("--expanded", action="store_true", help="Start in expanded mode")
    parser.add_argument("--tab", type=str, default=None, help="Initial expanded tab")
    parser.add_argument("--notify-test", action="store_true", help="Show a sample notification pill")
    parser.add_argument("--allow-multi", action="store_true", help="Allow multiple instances (for testing)")
    args = parser.parse_args()

    cfg = ConfigManager(Path(args.config) if args.config else None)
    log_level = str(cfg.get("system", "log_level", "INFO")).upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if not os.environ.get("DISPLAY"):
        logger.error("No DISPLAY environment variable set. Start inside an X11/XFCE session (or Xvfb).")
        return 1

    if not args.allow_multi and is_running("dynamic_island", exclude_self=True):
        logger.info("Dynamic Island is already running.")
        return 0

    if not cfg.get("dynamic_island", "enabled", True) and not args.allow_multi:
        logger.info("Dynamic Island is disabled in settings.")
        return 0

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if not args.allow_multi:
        write_pid("dynamic_island")

    window = DynamicIslandWindow(cfg, start_expanded=args.expanded)
    if args.tab:
        window.set_expanded(True, args.tab)
    if args.notify_test:
        window.push_notification("KaliOS Sonoma", "Dynamic Island ready · Glass active", "info", 6000, 0.82)

    ipc = IPCServer(IPC_SOCKET_PATH, window) if not args.allow_multi else None
    if ipc:
        ipc.start()

    wp_watcher = WallpaperThemeWatcher(cfg, interval_s=12.0) if not args.allow_multi else None
    if wp_watcher:
        wp_watcher.start()

    def _handle_sig(_sig, _frame):
        GLib.idle_add(Gtk.main_quit)

    signal.signal(signal.SIGTERM, _handle_sig)
    signal.signal(signal.SIGINT, _handle_sig)

    window.show_all()
    try:
        Gtk.main()
    finally:
        if wp_watcher:
            wp_watcher.stop()
        if ipc:
            ipc.stop()
        if not args.allow_multi:
            remove_pid("dynamic_island")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
