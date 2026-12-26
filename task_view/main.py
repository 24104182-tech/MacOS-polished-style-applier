"""Standalone KaliOS Task View daemon with local Unix socket IPC."""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from core import TASK_VIEW_SOCKET_PATH
from core.config_manager import ConfigManager
from core.ipc import UnixIPCServer
from core.logging_config import configure_logging
from core.process_manager import is_running, remove_pid, write_pid
from task_view.overview import TaskViewWindow


class _TaskViewIPC(UnixIPCServer):
    def __init__(self, path: Path, win: TaskViewWindow) -> None:
        self.win = win
        super().__init__(path, self._dispatch, max_bytes=2048)

    def _dispatch(self, act: str, _cmd: dict) -> dict:
        if act == "toggle":
            GLib.idle_add(self._toggle)
            return {"ok": True}
        if act == "show":
            GLib.idle_add(self._show)
            return {"ok": True}
        if act == "expose":
            GLib.idle_add(self._expose)
            return {"ok": True}
        if act == "hide":
            GLib.idle_add(self.win.close_overview)
            return {"ok": True}
        if act == "reload":
            GLib.idle_add(self._reload)
            return {"ok": True}
        if act == "status":
            return {"ok": True, "visible": bool(self.win.get_visible())}
        if act == "quit":
            GLib.idle_add(Gtk.main_quit)
            return {"ok": True}
        return {"ok": False, "error": f"unknown action: {act}"}

    def _reload(self) -> bool:
        self.win.cfg.load()
        if self.win.get_visible():
            self.win.refresh(async_previews=True)
        return False

    def _show(self) -> bool:
        self.win._app_filter = None
        self.win.refresh(async_previews=False)
        self.win.show_all()
        self.win.present()
        self.win._schedule_preview_refresh(self.win._refresh_gen)
        return False

    def _expose(self) -> bool:
        self.win.set_expose_for_active()
        self.win.refresh(async_previews=False)
        self.win.show_all()
        self.win.present()
        self.win._schedule_preview_refresh(self.win._refresh_gen)
        return False

    def _toggle(self) -> bool:
        if self.win.get_visible():
            self.win.close_overview()
        else:
            self._show()
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="KaliOS Sonoma Task View")
    parser.add_argument("--show", action="store_true", help="Show immediately on launch")
    parser.add_argument("--expose", action="store_true", help="Open filtered to focused app (App Exposé)")
    args = parser.parse_args()

    if not os.environ.get("DISPLAY"):
        return 1
    if is_running("task_view", exclude_self=True):
        return 0
    write_pid("task_view")
    cfg = ConfigManager()
    configure_logging("task_view", cfg.get("system", "log_level", "INFO"))
    win = TaskViewWindow(cfg)
    ipc = _TaskViewIPC(TASK_VIEW_SOCKET_PATH, win)
    ipc.start()
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(Gtk.main_quit))

    if args.expose:
        win.set_expose_for_active()
    if args.show or args.expose:
        win.refresh(async_previews=False)
        win.show_all()
        win.present()
        win._schedule_preview_refresh(win._refresh_gen)

    # In on-demand mode, gracefully reclaim ~80 MB RAM after 180s continuously hidden.
    idle_limit_s = int(cfg.get("system", "overlay_idle_exit_s", 180))
    if idle_limit_s > 0 and not bool(cfg.get("system", "preload_overlays", False)):
        hidden_since = [None]

        def _idle_reap() -> bool:
            if win.get_visible():
                hidden_since[0] = None
            elif hidden_since[0] is None:
                hidden_since[0] = time.monotonic()
            elif (time.monotonic() - hidden_since[0]) >= idle_limit_s:
                Gtk.main_quit()
                return False
            return True

        GLib.timeout_add_seconds(15, _idle_reap)

    try:
        Gtk.main()
    finally:
        ipc.stop()
        remove_pid("task_view")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
