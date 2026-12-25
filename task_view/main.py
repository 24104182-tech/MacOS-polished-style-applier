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
from core.process_manager import is_running, remove_pid, write_pid
from task_view.overview import TaskViewWindow


class _TaskViewIPC:
    def __init__(self, path: Path, win: TaskViewWindow) -> None:
        self.path = path
        self.win = win
        self._running = True
        self._sock: socket.socket | None = None

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        if self.path.exists():
            self.path.unlink()
        self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._sock.bind(str(self.path))
        os.chmod(self.path, 0o600)
        self._sock.listen(4)
        self._sock.settimeout(0.5)
        threading.Thread(target=self._serve, daemon=True).start()

    def stop(self) -> None:
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self.path.exists():
            try:
                self.path.unlink()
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
                    raw = conn.recv(2048).decode("utf-8", errors="ignore").strip()
                    cmd = json.loads(raw) if raw else {}
                    act = str(cmd.get("action", "")).lower()
                    if act == "toggle":
                        GLib.idle_add(self._toggle)
                        resp = {"ok": True}
                    elif act == "show":
                        GLib.idle_add(self._show)
                        resp = {"ok": True}
                    elif act == "expose":
                        GLib.idle_add(self._expose)
                        resp = {"ok": True}
                    elif act == "hide":
                        GLib.idle_add(self.win.close_overview)
                        resp = {"ok": True}
                    elif act == "status":
                        resp = {"ok": True, "visible": bool(self.win.get_visible())}
                    elif act == "quit":
                        GLib.idle_add(Gtk.main_quit)
                        resp = {"ok": True}
                    else:
                        resp = {"ok": False, "error": f"unknown action: {act}"}
                except Exception as exc:
                    resp = {"ok": False, "error": str(exc)}
                try:
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                except OSError:
                    pass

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
