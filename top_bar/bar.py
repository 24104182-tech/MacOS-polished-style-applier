"""Optional macOS Sonoma floating translucent top menu bar (separate from Dynamic Island)."""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

try:
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck  # type: ignore
except (ImportError, ValueError):
    Wnck = None

from core import PROJECT_ROOT
from core.config_manager import ConfigManager
from core.process_manager import is_running, remove_pid, send_ipc, write_pid
from dynamic_island.audio_monitor import AudioMonitor, AudioStats
from dynamic_island.battery_monitor import BatteryMonitor, BatteryStats
from dynamic_island.network_monitor import NetworkMonitor, NetworkStats
from dynamic_island.widgets import (
    draw_audio_icon,
    draw_battery_icon,
    draw_glass_surface,
    draw_wifi_icon,
    ellipsize,
)

logger = logging.getLogger("kalios.top_bar")


class FloatingTopBar(Gtk.Window):
    """Translucent rounded top menu bar with KaliOS logo, app menu, active app title, and indicators."""

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config_mgr = config_mgr
        self.net_mon = NetworkMonitor()
        self.bat_mon = BatteryMonitor()
        self.audio_mon = AudioMonitor()

        self._net = NetworkStats()
        self._bat = BatteryStats()
        self._audio = AudioStats()
        self._active_title = "Desktop"
        self._hit_regions: List[Tuple[float, float, float, float, Callable[[object], None]]] = []
        self._running = True
        self._has_rgba = False

        self._setup_window()
        self._setup_wnck()

        self._clock_id = GLib.timeout_add(1000, self._tick)
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def _setup_window(self) -> None:
        self.set_title("KaliOS Top Bar")
        self.set_role("kalios-top-bar")
        self.set_wmclass("kalios-top-bar", "KaliOS-Top-Bar")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_app_paintable(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.stick()
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_accept_focus(False)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)
            self._has_rgba = bool(screen.is_composited())

        css = Gtk.CssProvider()
        css.load_from_data(b"window, #kalios-topbar-area { background-color: transparent; background: none; }")
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.area = Gtk.DrawingArea()
        self.area.set_name("kalios-topbar-area")
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.area.connect("draw", self._on_draw)
        self.area.connect("button-press-event", self._on_click)
        self.add(self.area)

        self.connect("realize", lambda *_: self._reposition())
        self.connect("destroy", self._on_destroy)
        self._reposition()

    def _setup_wnck(self) -> None:
        if Wnck is None:
            return
        try:
            screen = Wnck.Screen.get_default()
            if screen is not None:
                screen.connect("active-window-changed", self._on_active_win_changed)
        except (AttributeError, TypeError, GLib.Error):
            pass

    def _on_active_win_changed(self, screen, _prev) -> None:
        try:
            win = screen.get_active_window()
            if win is None:
                self._active_title = "Desktop"
            else:
                name = win.get_application().get_name() if win.get_application() else ""
                title = win.get_name() or name or "Desktop"
                self._active_title = title.split(" — ")[-1].split(" - ")[-1][:36]
            self.area.queue_draw()
        except (AttributeError, TypeError):
            pass

    def _reposition(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        mon = display.get_primary_monitor() or (display.get_monitor(0) if display.get_n_monitors() > 0 else None)
        if mon is None:
            return
        geo = mon.get_geometry()
        side = int(self.config_mgr.get("top_bar", "side_margin", 12))
        top = int(self.config_mgr.get("top_bar", "top_margin", 6))
        h = int(self.config_mgr.get("top_bar", "height", 30))
        w = max(480, geo.width - side * 2)
        self.set_size_request(w, h + 12)
        self.resize(w, h + 12)
        self.move(geo.x + side, geo.y + top)

    def _poll_once(self) -> None:
        self._net = self.net_mon.read()
        self._bat = self.bat_mon.read()
        self._audio = self.audio_mon.read()

    def _poll_loop(self) -> None:
        first = True
        while self._running:
            if not first:
                time.sleep(3.0)
            if not self._running:
                break
            try:
                self._poll_once()
                GLib.idle_add(self.area.queue_draw)
            except Exception:
                pass
            first = False

    def _tick(self) -> bool:
        self.area.queue_draw()
        return True

    def _on_destroy(self, *_args) -> None:
        self._running = False
        if self._clock_id:
            GLib.source_remove(self._clock_id)
            self._clock_id = 0

    def _on_click(self, _w, ev) -> bool:
        for x, y, w, h, cb in self._hit_regions:
            if x <= ev.x <= x + w and y <= ev.y <= y + h:
                cb(ev)
                return True
        return False

    def _popup_app_menu(self, ev) -> None:
        menu = Gtk.Menu()
        entries = [
            ("About KaliOS Sonoma", lambda: send_ipc({"action": "notify", "title": "KaliOS Sonoma Edition", "body": "v1.0.0 · XFCE Glass Desktop", "kind": "info"})),
            ("Toggle Dynamic Island", lambda: send_ipc({"action": "toggle"})),
            ("Open Settings…", lambda: subprocess.Popen([sys.executable, "-m", "settings_app.main"], cwd=str(PROJECT_ROOT), start_new_session=True)),
            ("Terminal", lambda: self._launch_first(["qterminal", "xfce4-terminal"])),
            ("File Manager", lambda: self._launch_first(["thunar"])),
            ("Restart Dynamic Island", lambda: subprocess.Popen([str(PROJECT_ROOT / "scripts" / "restart.sh")], start_new_session=True)),
            ("Hide Top Bar", lambda: Gtk.main_quit()),
        ]
        for label, cb in entries:
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda _m, fn=cb: fn())
            menu.append(mi)
        menu.show_all()
        menu.popup_at_pointer(ev)

    @staticmethod
    def _launch_first(cmds: List[str]) -> None:
        import shutil
        for c in cmds:
            if shutil.which(c):
                subprocess.Popen([c], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return

    def _on_draw(self, _widget, cr: cairo.Context) -> bool:
        self._hit_regions.clear()
        alloc = self.area.get_allocation()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.rectangle(0, 0, alloc.width, alloc.height)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)

        h = float(self.config_mgr.get("top_bar", "height", 30))
        rad = float(self.config_mgr.get("top_bar", "corner_radius", 12))
        op = float(self.config_mgr.get("top_bar", "opacity", 0.72))
        if not self._has_rgba:
            op = max(op, 0.94)
        font_family = str(self.config_mgr.get("appearance", "font_family", "Inter"))

        draw_glass_surface(cr, 0, 2, alloc.width, h, rad, "#0E1016", op, 0.14, shadow_enabled=True)

        cy = 2 + h / 2.0
        lx = 14.0

        # Left: KaliOS Dragon/Diamond emblem + App Menu
        if self.config_mgr.get("top_bar", "show_logo", True):
            cr.save()
            cr.set_source_rgba(0.95, 0.97, 1.0, 0.95)
            cr.move_to(lx + 7, cy - 7)
            cr.line_to(lx + 14, cy)
            cr.line_to(lx + 7, cy + 7)
            cr.line_to(lx, cy)
            cr.close_path()
            cr.fill()
            cr.set_source_rgba(0.04, 0.52, 1.0, 0.95)
            cr.arc(lx + 7, cy, 2.5, 0, 6.283)
            cr.fill()
            cr.restore()
            self._hit_regions.append((lx - 4, 2, 24, h, self._popup_app_menu))
            lx += 24.0

        if self.config_mgr.get("top_bar", "show_app_menu", True):
            for label in ("KaliOS", "Apps", "System"):
                cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if label == "KaliOS" else cairo.FONT_WEIGHT_NORMAL)
                cr.set_font_size(11.6)
                cr.set_source_rgba(1, 1, 1, 0.95 if label == "KaliOS" else 0.78)
                ext = cr.text_extents(label)
                cr.move_to(lx, cy + ext.height / 2.0 - 0.5)
                cr.show_text(label)
                self._hit_regions.append((lx - 4, 2, ext.x_advance + 8, h, self._popup_app_menu))
                lx += ext.x_advance + 16.0

        # Center: active application title (skipped cleanly if too narrow)
        if self.config_mgr.get("top_bar", "show_active_title", True) and alloc.width >= 900:
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.5)
            title = ellipsize(cr, self._active_title, 260)
            te = cr.text_extents(title)
            cr.set_source_rgba(1, 1, 1, 0.72)
            cr.move_to((alloc.width - te.width) / 2.0, cy + te.height / 2.0 - 0.5)
            cr.show_text(title)

        # Right: clock + tray indicators
        rx = alloc.width - 14.0
        if self.config_mgr.get("top_bar", "show_clock", True):
            now_txt = datetime.now().strftime("%a %b %-d  %-I:%M %p")
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.4)
            ce = cr.text_extents(now_txt)
            cr.set_source_rgba(1, 1, 1, 0.92)
            cr.move_to(rx - ce.x_advance, cy + ce.height / 2.0 - 0.5)
            cr.show_text(now_txt)
            self._hit_regions.append((rx - ce.x_advance - 4, 2, ce.x_advance + 8, h, lambda _e: send_ipc({"action": "toggle"})))
            rx -= ce.x_advance + 16.0

        if self.config_mgr.get("top_bar", "show_tray_indicators", True):
            if self._bat.present:
                draw_battery_icon(cr, rx - 22, cy - 5.5, 22, 11, self._bat.percent, self._bat.charging, True)
                rx -= 28.0
                pct_txt = f"{self._bat.percent:.0f}%"
                cr.set_font_size(10.8)
                pe = cr.text_extents(pct_txt)
                cr.set_source_rgba(1, 1, 1, 0.85)
                cr.move_to(rx - pe.x_advance, cy + pe.height / 2.0 - 0.5)
                cr.show_text(pct_txt)
                rx -= pe.x_advance + 14.0
            draw_audio_icon(cr, rx - 7, cy, 14, self._audio.volume_percent, self._audio.muted, self._audio.available)
            rx -= 26.0
            draw_wifi_icon(cr, rx - 7, cy, 15, self._net.connected, self._net.signal_percent, is_ethernet=(self._net.connection_type == "ethernet"))

        return True


def main() -> int:
    cfg = ConfigManager()
    if not os.environ.get("DISPLAY"):
        logger.error("No DISPLAY set.")
        return 1
    if is_running("top_bar", exclude_self=True):
        return 0
    write_pid("top_bar")
    win = FloatingTopBar(cfg)
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(Gtk.main_quit))
    win.show_all()
    try:
        Gtk.main()
    finally:
        remove_pid("top_bar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
