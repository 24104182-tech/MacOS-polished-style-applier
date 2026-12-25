"""Compact Top-Right Frosted Glass Status Pill (Ref 2 inspired) launching Control Center."""

from __future__ import annotations

import json
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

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

from core import CONTROL_CENTER_SOCKET_PATH, PROJECT_ROOT, RUNTIME_DIR
from core.config_manager import ConfigManager
from core.panel_sync import broadcast_panel_visibility, send_socket_cmd
from core.process_manager import is_running, remove_pid, spawn_detached, write_pid
from dynamic_island.audio_monitor import AudioMonitor, AudioStats
from dynamic_island.battery_monitor import BatteryMonitor, BatteryStats
from dynamic_island.bluetooth_monitor import BluetoothMonitor, BluetoothStats
from dynamic_island.network_monitor import NetworkMonitor, NetworkStats
from dynamic_island.widgets import (
    draw_audio_icon,
    draw_battery_icon,
    draw_bluetooth_icon,
    draw_liquid_glass_pill,
    draw_power_icon,
    draw_wifi_icon,
    rounded_rect,
)

logger = logging.getLogger("kalios.status_pill")
STATUS_PILL_SOCKET_PATH = RUNTIME_DIR / "status_pill.sock"

PAD_X = 12
PAD_Y = 8
PILL_H = 34


def _draw_cc_toggles_icon(cr: cairo.Context, cx: float, cy: float, size: float) -> None:
    """macOS/Ref 2 style two stacked mini toggle sliders icon."""
    cr.save()
    w = size * 0.95
    h = size * 0.38
    x = cx - w / 2.0
    # Top pill (filled knob right)
    rounded_rect(cr, x, cy - h - 1.2, w, h, h / 2.0)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.34)
    cr.fill_preserve()
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.85)
    cr.set_line_width(0.85)
    cr.stroke()
    cr.new_sub_path()
    cr.arc(x + w - h / 2.0, cy - h / 2.0 - 1.2, h * 0.38, 0, 6.283)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.98)
    cr.fill()
    # Bottom pill (knob left)
    rounded_rect(cr, x, cy + 1.2, w, h, h / 2.0)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.16)
    cr.fill_preserve()
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.78)
    cr.set_line_width(0.85)
    cr.stroke()
    cr.new_sub_path()
    cr.arc(x + h / 2.0, cy + h / 2.0 + 1.2, h * 0.38, 0, 6.283)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.92)
    cr.fill()
    cr.restore()


class TopRightStatusPill(Gtk.Window):
    """Mounted top-right frosted pill showing Wi-Fi, BT, Audio %, Battery %, Control glyph, Clock, Power."""

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.cfg = config_mgr
        self.net_mon = NetworkMonitor()
        self.bt_mon = BluetoothMonitor()
        self.bat_mon = BatteryMonitor()
        self.audio_mon = AudioMonitor()

        self._lock = threading.Lock()
        self._net = NetworkStats()
        self._bt = BluetoothStats()
        self._bat = BatteryStats()
        self._audio = AudioStats()
        self._running = True
        self._has_rgba = False
        self._hovered = False
        self._tucked = False  # Tucks cleanly when a maximized/fullscreen window covers top-right Close/Max/Min buttons
        self._sync_forced_show = False
        self._hide_timer_id: Optional[int] = None
        self._last_clock = ""
        self._last_input_rect: Optional[Tuple[int, int, int, int]] = None
        self._audio_override_until = 0.0
        self._wnck_screen = None
        self._wnck_active = None
        self._wnck_handlers = []
        self._ws_hit_rects: list[Tuple[float, float, float, float, int]] = []
        self._active_ws_idx = 0
        self._ws_count = 4

        self._setup_window()
        self._setup_wnck()

        threading.Thread(target=self._poll_loop, daemon=True).start()
        self._clock_id = GLib.timeout_add(1000, self._tick_clock)

    def _setup_window(self) -> None:
        self.set_title("KaliOS Status Pill")
        self.set_role("kalios-status-pill")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            self.set_wmclass("kalios-status-pill", "KaliOS-Status-Pill")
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
        css.load_from_data(b"window, #kalios-status-pill-area { background-color: transparent; background: none; }")
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.area = Gtk.DrawingArea()
        self.area.set_name("kalios-status-pill-area")
        self.area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.SCROLL_MASK
        )
        self.area.connect("draw", self._on_draw)
        self.area.connect("button-press-event", self._on_click)
        self.area.connect("enter-notify-event", self._on_enter)
        self.area.connect("leave-notify-event", self._on_leave)
        self.area.connect("scroll-event", self._on_scroll)
        self.add(self.area)

        self.connect("realize", lambda *_: self._reposition())
        self.connect("destroy", self._on_destroy)
        display = Gdk.Display.get_default()
        if display:
            display.connect("monitor-added", lambda *_: GLib.idle_add(self._reposition))
            display.connect("monitor-removed", lambda *_: GLib.idle_add(self._reposition))
        if screen:
            screen.connect("size-changed", lambda *_: GLib.idle_add(self._reposition))
            screen.connect("composited-changed", self._on_composited)
        self._reposition()

    def _on_composited(self, screen: Gdk.Screen) -> None:
        self._has_rgba = bool(screen.is_composited())
        self.area.queue_draw()

    def _pill_width(self) -> int:
        return 396

    def _reposition(self) -> bool:
        display = Gdk.Display.get_default()
        if display is None:
            return False
        mon = display.get_primary_monitor() or (display.get_monitor(0) if display.get_n_monitors() > 0 else None)
        if mon is None:
            return False
        g = mon.get_geometry()
        pw = self._pill_width()
        win_w = pw + PAD_X * 2
        win_h = PILL_H + PAD_Y * 2
        top_margin = int(self.cfg.get("control_center", "pill_top_margin", 6))
        right_margin = int(self.cfg.get("control_center", "right_margin", 12))
        self.set_size_request(win_w, win_h)
        self.resize(win_w, win_h)
        self.move(g.x + g.width - win_w - max(0, right_margin - PAD_X), g.y + max(0, top_margin - PAD_Y))
        self.set_keep_above(True)
        return False

    # ---------------- Wnck Smart Hide (protects right-side Close/Max/Min buttons) ----------------

    _OWN_CLASSES = frozenset({
        "kalios-status-pill",
        "kalios-control-center",
        "kalios-dynamic-island",
        "kalios-liquid-dock",
        "kalios-task-view",
        "kalios-top-bar",
    })

    def _setup_wnck(self) -> None:
        if Wnck is None:
            return
        try:
            screen = Wnck.Screen.get_default()
            if screen is None:
                return
            self._wnck_screen = screen
            screen.connect("active-window-changed", self._on_active_changed)
            screen.connect("active-workspace-changed", lambda *_: GLib.idle_add(self._sync_ws_state))
            screen.connect("workspace-created", lambda *_: GLib.idle_add(self._sync_ws_state))
            screen.connect("workspace-destroyed", lambda *_: GLib.idle_add(self._sync_ws_state))
            GLib.timeout_add(500, lambda: (self._sync_ws_state(), self._eval_tuck(), False)[2])
        except (AttributeError, TypeError, GLib.Error) as exc:
            logger.debug("Wnck unavailable in status pill: %s", exc)

    def _sync_ws_state(self) -> bool:
        if self._wnck_screen is None:
            return False
        try:
            self._ws_count = max(1, min(6, self._wnck_screen.get_workspace_count()))
            active = self._wnck_screen.get_active_workspace()
            self._active_ws_idx = active.get_number() if active is not None else 0
            self.area.queue_draw()
        except (AttributeError, TypeError, ValueError) as exc:
            logger.debug("Workspace state sync failed: %s", exc)
        return False

    def _on_active_changed(self, screen, _prev) -> None:
        if self._wnck_active is not None:
            for hid in self._wnck_handlers:
                try:
                    self._wnck_active.disconnect(hid)
                except (TypeError, AttributeError):
                    pass
        self._wnck_handlers.clear()
        self._wnck_active = screen.get_active_window()
        if self._wnck_active is not None:
            try:
                self._wnck_handlers.append(
                    self._wnck_active.connect("state-changed", lambda *_: GLib.idle_add(self._eval_tuck))
                )
                self._wnck_handlers.append(
                    self._wnck_active.connect("geometry-changed", lambda *_: GLib.idle_add(self._eval_tuck))
                )
            except (TypeError, AttributeError) as exc:
                logger.debug("Wnck signal bind failed: %s", exc)
        self._eval_tuck()

    def _pointer_inside_pill(self) -> bool:
        try:
            display = Gdk.Display.get_default()
            if display is None:
                return False
            seat = display.get_default_seat()
            ptr = seat.get_pointer() if seat else None
            if ptr is None:
                return False
            _, px, py = ptr.get_position()
            wx, wy = self.get_position()
            ww, wh = self.get_size()
            if self._tucked:
                return (wx + ww - 84) <= px <= (wx + ww) and wy <= py <= (wy + 12)
            return (wx - 4) <= px <= (wx + ww + 4) and wy <= py <= (wy + wh + 6)
        except (AttributeError, TypeError, ValueError):
            return False

    def _cancel_hide_timer(self) -> None:
        if self._hide_timer_id is not None:
            GLib.source_remove(self._hide_timer_id)
            self._hide_timer_id = None

    def sync_show(self) -> None:
        """Reveal top-right Status Pill together with Dynamic Island and Liquid Dock."""
        self._cancel_hide_timer()
        self._sync_forced_show = True
        if self._tucked:
            self._tucked = False
        self.set_keep_above(True)
        self.area.queue_draw()
        # Safety net in case peer exits without sending sync_hide.
        self._hide_timer_id = GLib.timeout_add(2500, self._safety_release_sync)

    def _safety_release_sync(self) -> bool:
        self._hide_timer_id = None
        if not self._hovered and self._sync_forced_show:
            self._sync_forced_show = False
            self._eval_tuck()
        return False

    def sync_hide(self) -> None:
        """Coordinate tucking back once peers are no longer hovered."""
        self._sync_forced_show = False
        if not self._hovered:
            self._cancel_hide_timer()
            self._hide_timer_id = GLib.timeout_add(420, self._delayed_tuck_check)

    def _delayed_tuck_check(self) -> bool:
        self._hide_timer_id = None
        if self._pointer_inside_pill():
            self._hovered = True
            self._hide_timer_id = GLib.timeout_add(500, self._delayed_tuck_check)
            return False
        self._hovered = False
        if not self._sync_forced_show:
            self._eval_tuck()
        return False

    def _eval_tuck(self) -> bool:
        if self._hovered or self._sync_forced_show or self._wnck_screen is None:
            return False
        if not bool(self.cfg.get("control_center", "pill_intellihide", True)):
            self._tucked = False
            self.area.queue_draw()
            return False
        win = self._wnck_screen.get_active_window()
        tuck = False
        if win is not None:
            wtype = win.get_window_type()
            wcls = (win.get_class_group_name() or "").lower()
            if wtype not in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK) and wcls not in self._OWN_CLASSES:
                if win.is_fullscreen() or win.is_maximized():
                    tuck = True
                else:
                    try:
                        wx, wy, ww, _wh = win.get_geometry()
                        px, py = self.get_position()
                        pw, _ph = self.get_size()
                        if (wx + ww) > (px + PAD_X) and wy < (py + PAD_Y + PILL_H):
                            tuck = True
                    except (AttributeError, TypeError, ValueError):
                        pass
        if tuck != self._tucked:
            self._tucked = tuck
            self.area.queue_draw()
        return False

    # ---------------- Polling ----------------

    def _poll_once(self) -> None:
        net = self.net_mon.read()
        bt = self.bt_mon.read()
        bat = self.bat_mon.read()
        aud = self.audio_mon.read()
        with self._lock:
            self._net = net
            self._bt = bt
            self._bat = bat
            if time.monotonic() >= self._audio_override_until:
                self._audio = aud
        if not self._tucked or self._hovered:
            GLib.idle_add(self.area.queue_draw)

    def _poll_loop(self) -> None:
        first = True
        while self._running:
            if not first:
                time.sleep(6.0)
            if not self._running:
                break
            try:
                self._poll_once()
            except Exception:
                pass
            first = False

    def _tick_clock(self) -> bool:
        if self._tucked and not self._hovered:
            return True
        now = datetime.now().strftime("%a %-I:%M %p")
        if now != self._last_clock:
            self._last_clock = now
            self.area.queue_draw()
        return True

    # ---------------- Events ----------------

    def _on_enter(self, _w, _ev) -> bool:
        self._hovered = True
        self._cancel_hide_timer()
        self._tucked = False
        self.set_keep_above(True)
        self.area.queue_draw()
        # Synchronize: show Dynamic Island and Liquid Dock together!
        broadcast_panel_visibility(True, source="status_pill")
        return False

    def _on_leave(self, _w, _ev) -> bool:
        self._hovered = False
        broadcast_panel_visibility(False, source="status_pill")
        self._cancel_hide_timer()
        self._hide_timer_id = GLib.timeout_add(420, self._delayed_tuck_check)
        return False

    def _on_scroll(self, _w, ev) -> bool:
        with self._lock:
            avail = self._audio.available
            cur = self._audio.volume_percent
            muted = self._audio.muted
        if not avail:
            return False
        if ev.direction == Gdk.ScrollDirection.UP:
            nxt = max(0, min(100, (0 if muted else cur) + 5))
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            nxt = max(0, min(100, cur - 5))
        else:
            return False
        with self._lock:
            self._audio.volume_percent = nxt
            self._audio.muted = False
            self._audio_override_until = time.monotonic() + 0.9
        self.area.queue_draw()
        threading.Thread(target=lambda: self.audio_mon.set_volume(nxt, unmute=True), daemon=True).start()
        return True

    def _on_click(self, _w, ev) -> bool:
        if ev.button == 3:
            self._popup_menu(ev)
            return True
        if ev.button == 1:
            for hx, hy, hw, hh, ws_idx in self._ws_hit_rects:
                if hx <= ev.x <= hx + hw and hy <= ev.y <= hy + hh:
                    if self._wnck_screen is not None:
                        try:
                            ws = self._wnck_screen.get_workspace(ws_idx)
                            if ws is not None:
                                ws.activate(int(time.time()))
                        except (AttributeError, TypeError, GLib.Error) as exc:
                            logger.debug("Workspace switch failed: %s", exc)
                    return True
            self._toggle_control_center()
            return True
        return False

    def _popup_menu(self, ev) -> None:
        menu = Gtk.Menu()
        for label, cb in (
            ("Open Control Center", self._toggle_control_center),
            ("KaliOS Settings…", lambda: spawn_detached([sys.executable, "-m", "settings_app.main"], cwd=str(PROJECT_ROOT))),
            ("Power Options…", lambda: spawn_detached(["xfce4-session-logout"])),
            ("Quit Status Pill", Gtk.main_quit),
        ):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda _m, f=cb: f())
            menu.append(mi)
        menu.show_all()
        menu.popup_at_pointer(ev)

    def _toggle_control_center(self) -> None:
        if send_socket_cmd(CONTROL_CENTER_SOCKET_PATH, {"action": "toggle"}, timeout=0.35) is not None:
            return
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{PROJECT_ROOT}:{env.get('PYTHONPATH', '')}"
        spawn_detached([sys.executable, "-m", "control_center.main", "--show"], cwd=str(PROJECT_ROOT), env=env)

    def _sync_input_shape(self, x: float, y: float, w: float, h: float) -> None:
        gdk_win = self.get_window()
        if gdk_win is None:
            return
        rect = (int(round(x)), int(round(y)), max(1, int(round(w))), max(1, int(round(h))))
        if rect == self._last_input_rect:
            return
        self._last_input_rect = rect
        try:
            gdk_win.input_shape_combine_region(cairo.Region(cairo.RectangleInt(*rect)), 0, 0)
        except (AttributeError, TypeError, cairo.Error) as exc:
            logger.debug("Status pill input mask failed: %s", exc)

    def _on_destroy(self, *_args) -> None:
        self._running = False
        if self._clock_id:
            GLib.source_remove(self._clock_id)
            self._clock_id = 0

    # ---------------- Rendering ----------------

    def _on_draw(self, _w, cr: cairo.Context) -> bool:
        alloc = self.area.get_allocation()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.rectangle(0, 0, alloc.width, alloc.height)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)

        # Tucked mode (maximized window active): subtle edge bar well clear of right Close/Max/Min buttons
        if self._tucked and not self._hovered:
            bar_w = 58.0
            bx = alloc.width - PAD_X - bar_w
            by = 2.0
            # Keep hover strip strictly at very top edge (5px) so app titlebar buttons stay 100% clickable!
            self._sync_input_shape(bx - 6.0, 0.0, bar_w + 12.0, 6.0)
            rounded_rect(cr, bx, by, bar_w, 4.0, 2.0)
            cr.set_source_rgba(0.95, 0.65, 0.32, 0.65)
            cr.fill()
            return True

        pw = float(self._pill_width())
        px = alloc.width - PAD_X - pw
        py = float(PAD_Y)
        self._sync_input_shape(px, py, pw, float(PILL_H))

        tint = str(self.cfg.get("dynamic_island", "glass_tint", "#181B24"))
        rim = str(self.cfg.get("appearance", "rim_color", "#DCE8FF"))
        font_family = str(self.cfg.get("appearance", "font_family", "Inter"))

        draw_liquid_glass_pill(
            cr,
            px,
            py,
            pw,
            float(PILL_H),
            radius=float(PILL_H) / 2.0,
            tint_hex=tint,
            opacity=0.46 if self._has_rgba else 0.90,
            rim_opacity=0.44,
            shadow_enabled=True,
            rim_hex=rim,
        )

        with self._lock:
            net = self._net
            bt = self._bt
            bat = self._bat
            aud = self._audio

        cy = py + PILL_H / 2.0
        lx = px + 14.0

        # Wi-Fi
        draw_wifi_icon(cr, lx + 7.0, cy, 14.0, net.connected, net.signal_percent, is_ethernet=(net.connection_type == "ethernet"))
        lx += 24.0

        # Bluetooth
        if bt.available:
            draw_bluetooth_icon(cr, lx + 5.0, cy, 13.0, bt.powered, bool(bt.connected_device))
            lx += 19.0

        # Audio icon + live %
        draw_audio_icon(cr, lx + 6.0, cy, 13.5, aud.volume_percent, aud.muted, aud.available)
        lx += 16.0
        vol_txt = "Mute" if aud.muted else (f"{aud.volume_percent}%" if aud.available else "--")
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10.2)
        cr.set_source_rgba(1.0, 0.45, 0.40, 0.92) if aud.muted else cr.set_source_rgba(1.0, 1.0, 1.0, 0.88)
        ve = cr.text_extents(vol_txt)
        cr.move_to(lx, cy + ve.height / 2.0 - 0.5)
        cr.show_text(vol_txt)
        lx += ve.x_advance + 12.0

        # Battery icon + %
        if bat.present:
            draw_battery_icon(cr, lx, cy - 5.5, 20.0, 11.0, bat.percent, bat.charging, True)
            lx += 24.0
            btxt = f"{bat.percent:.0f}%"
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.90)
            be = cr.text_extents(btxt)
            cr.move_to(lx, cy + be.height / 2.0 - 0.5)
            cr.show_text(btxt)
            lx += be.x_advance + 10.0

        # Compact clickable workspace dots (1..N)
        self._ws_hit_rects.clear()
        dot_gap = 10.0
        for wi in range(self._ws_count):
            dx = lx + wi * dot_gap + 4.0
            active = wi == self._active_ws_idx
            cr.new_sub_path()
            cr.arc(dx, cy, 3.2 if active else 2.2, 0, 6.283)
            cr.set_source_rgba(0.96, 0.64, 0.30, 0.98) if active else cr.set_source_rgba(1.0, 1.0, 1.0, 0.34)
            cr.fill()
            self._ws_hit_rects.append((dx - 5.0, cy - 10.0, 10.0, 20.0, wi))

        # Right side: Power glyph, Control Center toggles glyph, Clock
        rx = px + pw - 13.0
        draw_power_icon(cr, rx - 6.0, cy, 12.0)
        rx -= 22.0

        _draw_cc_toggles_icon(cr, rx - 8.0, cy, 15.0)
        rx -= 24.0

        clock_txt = datetime.now().strftime("%a %-I:%M %p")
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10.6)
        ce = cr.text_extents(clock_txt)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.95)
        cr.move_to(rx - ce.x_advance, cy + ce.height / 2.0 - 0.5)
        cr.show_text(clock_txt)
        return True


class _PillIPC:
    def __init__(self, path: Path, win: TopRightStatusPill) -> None:
        self.path = path
        self.win = win
        self._running = True
        self._sock: socket.socket | None = None

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                self.path.unlink()
            except OSError:
                pass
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
                    raw = conn.recv(1024).decode("utf-8", errors="ignore").strip()
                    cmd = json.loads(raw) if raw else {}
                    act = str(cmd.get("action", "")).lower()
                    if act == "sync_show":
                        GLib.idle_add(self.win.sync_show)
                        resp: Dict[str, Any] = {"ok": True}
                    elif act == "sync_hide":
                        GLib.idle_add(self.win.sync_hide)
                        resp = {"ok": True}
                    elif act == "reload":
                        self.win.cfg.load()
                        GLib.idle_add(self.win._reposition)
                        GLib.idle_add(self.win.area.queue_draw)
                        resp = {"ok": True}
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


def main() -> int:
    if not os.environ.get("DISPLAY"):
        return 1
    if is_running("status_pill", exclude_self=True):
        return 0
    write_pid("status_pill")
    cfg = ConfigManager()
    win = TopRightStatusPill(cfg)
    ipc = _PillIPC(STATUS_PILL_SOCKET_PATH, win)
    ipc.start()
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(Gtk.main_quit))
    win.show_all()
    try:
        Gtk.main()
    finally:
        ipc.stop()
        remove_pid("status_pill")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
