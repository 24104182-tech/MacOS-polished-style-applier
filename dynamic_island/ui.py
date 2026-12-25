"""GTK 3.0 floating ARGB glassmorphism Dynamic Island window."""

from __future__ import annotations

import logging
import math
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

try:
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck  # type: ignore
except Exception:
    Wnck = None

from core import PROJECT_ROOT
from core.config_manager import ConfigManager
from core.panel_sync import broadcast_panel_visibility
from dynamic_island.animations import (
    AnimationEngine,
    ease_in_out_cubic,
    ease_out_back,
    ease_out_cubic,
    lerp,
)
from dynamic_island.audio_monitor import AudioMonitor, AudioStats
from dynamic_island.battery_monitor import BatteryMonitor, BatteryStats
from dynamic_island.bluetooth_monitor import BluetoothMonitor, BluetoothStats
from dynamic_island.media_monitor import MediaInfo, MediaMonitor
from dynamic_island.network_monitor import NetworkMonitor, NetworkStats, format_speed
from dynamic_island.notifications import NotificationManager
from dynamic_island.system_monitor import SystemMonitor, SystemStats
from dynamic_island.widgets import (
    draw_audio_icon,
    draw_battery_icon,
    draw_bluetooth_icon,
    draw_equalizer,
    draw_glass_card,
    draw_glass_surface,
    draw_lock_icon,
    draw_media_button,
    draw_power_icon,
    draw_progress_bar,
    draw_ring_gauge,
    draw_settings_gear,
    draw_sparkline,
    draw_wifi_icon,
    ellipsize,
    hex_to_rgba,
    rounded_rect,
)

logger = logging.getLogger(__name__)

TABS = ("overview", "system", "network", "media")
SHADOW_PAD = 22  # Transparent canvas padding around pill so shadows never clip.


@dataclass
class HitRegion:
    name: str
    x: float
    y: float
    w: float
    h: float
    action: Callable[[float, float], None]

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h


class DynamicIslandWindow(Gtk.Window):
    """Standalone frameless, always-on-top, translucent macOS-inspired Dynamic Island."""

    def __init__(
        self,
        config_mgr: ConfigManager,
        start_expanded: bool = False,
        on_quit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config_mgr = config_mgr
        self._on_quit = on_quit

        # Monitors (polled in background thread to keep GTK main loop smooth).
        self.sys_mon = SystemMonitor()
        self.net_mon = NetworkMonitor()
        self.bat_mon = BatteryMonitor()
        self.bt_mon = BluetoothMonitor()
        self.audio_mon = AudioMonitor()
        self.media_mon = MediaMonitor()
        self.notif_mgr = NotificationManager(
            default_duration_ms=int(self.config_mgr.get("dynamic_island", "notification_duration_ms", 3200))
        )

        # Cached telemetry snapshot.
        self._lock = threading.Lock()
        self._sys = SystemStats()
        self._net = NetworkStats()
        self._bat = BatteryStats()
        self._bt = BluetoothStats()
        self._audio = AudioStats()
        self._media = MediaInfo()
        self._last_bat_plugged: Optional[bool] = None
        self._last_low_bat_alert = False
        self._last_net_conn: Optional[bool] = None
        self._last_audio_vol: Optional[int] = None
        self._last_audio_muted: Optional[bool] = None

        # Visual & animation state.
        self._expanded = False
        self._transition_gen = 0
        self._expand_progress = 0.0  # 0.0 = collapsed, 1.0 = expanded
        self._content_alpha = 1.0
        self._hover_boost = 0.0
        self._hovered = False
        self._eq_phase = 0.0
        self._active_tab = str(self.config_mgr.get("dynamic_island", "default_tab", "overview"))
        if self._active_tab not in TABS:
            self._active_tab = "overview"
        self._hit_regions: List[HitRegion] = []
        self._auto_collapse_id: Optional[int] = None
        self._poll_running = True
        self._dragging_volume = False
        self._drag_slider_bounds: Optional[Tuple[float, float]] = None
        self._vol_lock = threading.Lock()
        self._pending_vol: Optional[int] = None
        self._vol_worker_active = False
        self._audio_override_until = 0.0
        self._dragging_window = False
        self._drag_moved = False
        self._drag_start_root = (0.0, 0.0)
        self._drag_start_win = (0, 0)
        self._has_rgba = False
        self._last_input_rect: Optional[Tuple[int, int, int, int]] = None
        self._last_strut_top: int = -1
        self._last_clock_str: str = ""
        self._last_slow_poll_ts: float = 0.0
        # Intelligent auto-hide state (via Wnck events)
        self._auto_hidden = False
        self._fullscreen_active = False
        self._sync_forced_show = False
        self._intellihide_progress = 0.0  # 0.0 = visible, 1.0 = tucked to thin hover strip
        self._wnck_screen = None
        self._wnck_active_win = None
        self._wnck_active_handlers: List[int] = []

        # Animation engine.
        self.anim = AnimationEngine(
            enabled=bool(self.config_mgr.get("dynamic_island", "animations_enabled", True)),
            speed=float(self.config_mgr.get("dynamic_island", "animation_speed", 1.0)),
            fps=60,
        )

        self._setup_window()
        self._connect_signals()
        self._setup_intellihide()

        # Seed fast local sysfs/proc stats synchronously; run slow D-Bus/CLI probes off-thread.
        self._sys = self.sys_mon.read()

        # Start timers & background polling (first poll runs immediately with zero delay).
        self._clock_id = GLib.timeout_add(1000, self._on_clock_tick)
        self._eq_id: Optional[int] = None
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

        # Size/position before show.
        self._update_window_geometry()
        if start_expanded:
            self._expanded = True
            self._expand_progress = 1.0
            self._update_window_geometry()

    def _setup_window(self) -> None:
        self.set_title("KaliOS Dynamic Island")
        self.set_role("kalios-dynamic-island")
        self.set_wmclass("kalios-dynamic-island", "KaliOS-Dynamic-Island")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_app_paintable(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.stick()
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_accept_focus(False)

        # Enable ARGB RGBA visual for true transparency.
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
            self._has_rgba = True
        elif visual is not None:
            # Set RGBA visual anyway so transparency works once Picom starts.
            self.set_visual(visual)
            self._has_rgba = False

        # Transparent GtkWindow base via CSS.
        css = Gtk.CssProvider()
        css.load_from_data(b"window, #kalios-island-area { background-color: transparent; background: none; }")
        Gtk.StyleContext.add_provider_for_screen(
            screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.area = Gtk.DrawingArea()
        self.area.set_name("kalios-island-area")
        self.area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.SCROLL_MASK
        )
        self.add(self.area)

    def _connect_signals(self) -> None:
        self.area.connect("draw", self._on_draw)
        self.area.connect("button-press-event", self._on_button_press)
        self.area.connect("button-release-event", self._on_button_release)
        self.area.connect("motion-notify-event", self._on_motion)
        self.area.connect("enter-notify-event", self._on_enter)
        self.area.connect("leave-notify-event", self._on_leave)
        self.area.connect("scroll-event", self._on_scroll)
        self.connect("key-press-event", self._on_key_press)
        self.connect("destroy", self._on_destroy)
        self.connect("realize", lambda *_: self._reposition_top_center())

        display = Gdk.Display.get_default()
        if display is not None:
            try:
                display.connect("monitor-added", lambda *_: GLib.idle_add(self._reposition_top_center))
                display.connect("monitor-removed", lambda *_: GLib.idle_add(self._reposition_top_center))
            except Exception:
                pass
        screen = self.get_screen()
        if screen is not None:
            try:
                screen.connect("size-changed", lambda *_: GLib.idle_add(self._reposition_top_center))
                screen.connect("composited-changed", self._on_composited_changed)
            except Exception:
                pass

    def _on_composited_changed(self, screen: Gdk.Screen) -> None:
        self._has_rgba = bool(screen.is_composited())
        self.queue_draw()

    def _target_monitor_geometry(self) -> Tuple[int, int, int, int]:
        display = Gdk.Display.get_default()
        if display is None:
            return 0, 0, 1920, 1080
        idx = int(self.config_mgr.get("dynamic_island", "monitor_index", -1))
        monitor = None
        if 0 <= idx < display.get_n_monitors():
            monitor = display.get_monitor(idx)
        if monitor is None:
            monitor = display.get_primary_monitor()
        if monitor is None and display.get_n_monitors() > 0:
            monitor = display.get_monitor(0)
        if monitor is None:
            return 0, 0, 1920, 1080
        geo = monitor.get_geometry()
        return geo.x, geo.y, geo.width, geo.height

    def _current_pill_size(self) -> Tuple[float, float, float]:
        cfg = self.config_mgr
        cw = float(cfg.get("dynamic_island", "width", 420))
        ch = float(cfg.get("dynamic_island", "height", 48))
        cr = float(cfg.get("dynamic_island", "corner_radius", 24))
        ew = float(cfg.get("dynamic_island", "expanded_width", 620))
        eh = float(cfg.get("dynamic_island", "expanded_height", 340))
        er = float(cfg.get("dynamic_island", "expanded_corner_radius", 28))

        # Keep within monitor bounds nicely.
        _, _, mw, mh = self._target_monitor_geometry()
        ew = min(ew, max(380.0, mw - 40.0))
        eh = min(eh, max(200.0, mh - 80.0))

        # Slight notification bump when collapsed.
        active_notif = self.notif_mgr.current()
        if not self._expanded and self._expand_progress < 0.05 and active_notif is not None:
            cw = max(cw, 456.0)
            ch = max(ch, 58.0)

        t = self._expand_progress
        w = lerp(cw, ew, t)
        h = lerp(ch, eh, t)
        r = lerp(cr, er, t)
        return max(180.0, w), max(30.0, h), max(4.0, r)

    def _window_canvas_size(self) -> Tuple[int, int]:
        cw = float(self.config_mgr.get("dynamic_island", "width", 420))
        ch = float(self.config_mgr.get("dynamic_island", "height", 48))
        ew = float(self.config_mgr.get("dynamic_island", "expanded_width", 620))
        eh = float(self.config_mgr.get("dynamic_island", "expanded_height", 340))
        _, _, mw, mh = self._target_monitor_geometry()
        ew = min(ew, max(380.0, mw - 40.0))
        eh = min(eh, max(200.0, mh - 80.0))
        # Fixed canvas when animating prevents X11 resize jitter!
        if self._expanded or self.anim.is_active("expand"):
            max_w, max_h = max(cw, ew) + 32.0, max(ch, eh) + 24.0
        else:
            notif_bump_w = 40.0 if self.notif_mgr.current() else 0.0
            notif_bump_h = 14.0 if self.notif_mgr.current() else 0.0
            max_w = cw + notif_bump_w
            max_h = ch + notif_bump_h
        return int(math.ceil(max_w + SHADOW_PAD * 2)), int(math.ceil(max_h + SHADOW_PAD * 2))

    def _update_window_geometry(self) -> None:
        win_w, win_h = self._window_canvas_size()
        self.set_size_request(win_w, win_h)
        self.resize(win_w, win_h)
        self._reposition_top_center(win_w)
        GLib.idle_add(self._sync_input_shape_current)

    def _is_custom_positioned(self) -> bool:
        return (
            int(self.config_mgr.get("dynamic_island", "pos_x", -1)) >= 0
            and int(self.config_mgr.get("dynamic_island", "pos_y", -1)) >= 0
        )

    def _reposition_top_center(self, win_w: Optional[int] = None) -> bool:
        if win_w is None:
            win_w, win_h = self._window_canvas_size()
        else:
            _, win_h = self._window_canvas_size()
        mx, my, mw, mh = self._target_monitor_geometry()
        top_margin = int(self.config_mgr.get("dynamic_island", "top_margin", 6))

        if self._is_custom_positioned():
            # Anchor around saved pill center-top if user dragged it.
            saved_x = int(self.config_mgr.get("dynamic_island", "pos_x", -1))
            saved_y = int(self.config_mgr.get("dynamic_island", "pos_y", -1))
            x = max(mx - SHADOW_PAD, min(mx + mw - win_w + SHADOW_PAD, saved_x))
            y = max(my - 12, min(my + mh - 60, saved_y))
        else:
            x = mx + int((mw - win_w) / 2)
            y = my + max(0, top_margin - 12)

        self.move(x, y)
        self.set_keep_above(True)
        self._sync_top_strut(x, y, win_w)
        return False

    def _sync_input_shape(self, px: float, py: float, pw: float, ph: float) -> None:
        """Mask X11 input strictly to the visible pill so transparent shadow passes clicks through."""
        gdk_win = self.get_window()
        if gdk_win is None:
            return
        rect = (int(round(px)), int(round(py)), max(1, int(round(pw))), max(1, int(round(ph))))
        if rect == self._last_input_rect:
            return
        self._last_input_rect = rect
        try:
            region = cairo.Region(cairo.RectangleInt(*rect))
            gdk_win.input_shape_combine_region(region, 0, 0)
        except Exception as exc:
            logger.debug("input_shape_combine_region failed: %s", exc)

    def _sync_input_shape_current(self) -> bool:
        px, py, pw, ph, _ = self._pill_rect()
        self._sync_input_shape(px, py, pw, ph)
        return False

    def _sync_top_strut(self, win_x: int, win_y: int, win_w: int) -> None:
        """Reserve top strut ONLY when docked near top edge so maximized windows never hide behind pill."""
        gdk_win = self.get_window()
        if gdk_win is None:
            return
        reserve = bool(self.config_mgr.get("dynamic_island", "reserve_strut", True))
        mx, my, _, _ = self._target_monitor_geometry()
        top_margin = int(self.config_mgr.get("dynamic_island", "top_margin", 6))
        ch = int(self.config_mgr.get("dynamic_island", "height", 44))
        near_top = (win_y - my) <= (top_margin + 24)
        top_strut = (max(0, win_y - my) + 12 + ch + 4) if (reserve and near_top and not self._expanded) else (
            self._last_strut_top if (self._expanded and self._last_strut_top > 0) else 0
        )
        if top_strut == self._last_strut_top:
            return
        self._last_strut_top = top_strut
        try:
            import shutil
            if not shutil.which("xprop") or not hasattr(gdk_win, "get_xid"):
                return
            xid = hex(int(gdk_win.get_xid()))
            start_x = max(0, win_x + SHADOW_PAD)
            end_x = max(start_x, win_x + win_w - SHADOW_PAD)
            if top_strut > 0:
                partial_s = f"0, 0, {top_strut}, 0, 0, 0, 0, 0, {start_x}, {end_x}, 0, 0"
                basic_s = f"0, 0, {top_strut}, 0"
                subprocess.Popen(
                    ["xprop", "-id", xid, "-f", "_NET_WM_STRUT_PARTIAL", "32c", "-set", "_NET_WM_STRUT_PARTIAL", partial_s],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                subprocess.Popen(
                    ["xprop", "-id", xid, "-f", "_NET_WM_STRUT", "32c", "-set", "_NET_WM_STRUT", basic_s],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                subprocess.Popen(
                    ["xprop", "-id", xid, "-remove", "_NET_WM_STRUT_PARTIAL"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                subprocess.Popen(
                    ["xprop", "-id", xid, "-remove", "_NET_WM_STRUT"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except Exception as exc:
            logger.debug("Failed updating _NET_WM_STRUT_PARTIAL: %s", exc)

    def snap_to_top_center(self) -> None:
        self.config_mgr.set("dynamic_island", "pos_x", -1, autosave=False)
        self.config_mgr.set("dynamic_island", "pos_y", -1, autosave=True)
        self._last_strut_top = -1
        self._update_window_geometry()
        self.area.queue_draw()

    def _toggle_lock_position(self) -> None:
        locked = bool(self.config_mgr.get("dynamic_island", "locked", False))
        self.config_mgr.set("dynamic_island", "locked", not locked, autosave=True)

    def _toggle_reserve_strut(self) -> None:
        cur = bool(self.config_mgr.get("dynamic_island", "reserve_strut", False))
        self.config_mgr.set("dynamic_island", "reserve_strut", not cur, autosave=True)
        self._last_strut_top = -1
        self._reposition_top_center()

    def _toggle_intellihide(self) -> None:
        cur = bool(self.config_mgr.get("dynamic_island", "intellihide", True))
        self.config_mgr.set("dynamic_island", "intellihide", not cur, autosave=True)
        if cur:
            # Disabling intellihide: reveal island immediately.
            self._auto_hidden = False
            self._fullscreen_active = False
            if not self.get_visible():
                self.show_all()
            self._set_intellihide_progress(0.0)
        else:
            self._evaluate_intellihide()

    def _setup_intellihide(self) -> None:
        if Wnck is None:
            return
        try:
            screen = Wnck.Screen.get_default()
            if screen is None:
                return
            self._wnck_screen = screen
            screen.connect("active-window-changed", self._on_wnck_active_changed)
            screen.connect("window-closed", lambda *_: GLib.idle_add(self._evaluate_intellihide))
            GLib.timeout_add(600, lambda: (self._evaluate_intellihide(), False)[1])
        except Exception as exc:
            logger.debug("Wnck intellihide unavailable: %s", exc)

    def _on_wnck_active_changed(self, screen, _prev) -> None:
        # Disconnect previous active window handlers cleanly.
        if self._wnck_active_win is not None:
            for hid in self._wnck_active_handlers:
                try:
                    self._wnck_active_win.disconnect(hid)
                except Exception:
                    pass
        self._wnck_active_handlers.clear()
        self._wnck_active_win = screen.get_active_window()
        if self._wnck_active_win is not None:
            try:
                self._wnck_active_handlers.append(
                    self._wnck_active_win.connect("state-changed", lambda *_: GLib.idle_add(self._evaluate_intellihide))
                )
                self._wnck_active_handlers.append(
                    self._wnck_active_win.connect("geometry-changed", lambda *_: GLib.idle_add(self._evaluate_intellihide))
                )
            except Exception:
                pass
        self._evaluate_intellihide()

    def sync_show(self) -> None:
        """Called via IPC when cursor moves to the bottom dock so BOTH panels reveal together."""
        self._sync_forced_show = True
        self._fullscreen_active = False
        if not self.get_visible():
            self.show_all()
            self._reposition_top_center()
        self._auto_hidden = False
        self.set_keep_above(True)
        self.anim.animate(
            "intellihide",
            self._intellihide_progress,
            0.0,
            0.18,
            self._set_intellihide_progress,
            easing=ease_out_cubic,
        )

    def sync_hide(self) -> None:
        """Called via IPC when cursor leaves the bottom dock."""
        self._sync_forced_show = False
        if not self._hovered and not self._expanded:
            GLib.timeout_add(700, lambda: (self._evaluate_intellihide(), False)[1])

    def _evaluate_intellihide(self) -> bool:
        if self._hovered or self._expanded or self._sync_forced_show:
            return False
        if not bool(self.config_mgr.get("dynamic_island", "intellihide", True)):
            self._auto_hidden = False
            self._fullscreen_active = False
            if not self.get_visible():
                self.show_all()
            return False
        if self._wnck_screen is None:
            return False
        win = self._wnck_screen.get_active_window()
        should_hide_full = False
        should_tuck = False
        if win is not None:
            wtype = win.get_window_type()
            wcls = (win.get_class_group_name() or "").lower()
            # Ignore our own windows, desktop, and dock windows by WM class (not title).
            if wtype not in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK) and wcls not in (
                "kalios-dynamic-island",
                "kalios-liquid-dock",
                "kalios-status-pill",
                "kalios-control-center",
                "kalios-task-view",
                "kalios-top-bar",
            ):
                if win.is_fullscreen():
                    should_hide_full = True
                elif not self._hovered and not self._expanded and self.notif_mgr.current() is None:
                    if win.is_maximized():
                        should_tuck = True
                    else:
                        try:
                            wx, wy, ww, wh = win.get_geometry()
                            ix, iy = self.get_position()
                            iw, ih = self.get_size()
                            # Check overlap with visible pill zone (ignore shadow pad).
                            px0, px1 = ix + SHADOW_PAD, ix + iw - SHADOW_PAD
                            py0, py1 = iy + 10, iy + 54
                            if wx < px1 and (wx + ww) > px0 and wy < py1 and (wy + wh) > py0:
                                should_tuck = True
                        except Exception:
                            pass

        self._fullscreen_active = should_hide_full
        if should_hide_full:
            if self.get_visible():
                self.hide()
            return False

        if not self.get_visible():
            self.show_all()
            self._reposition_top_center()

        if should_tuck != self._auto_hidden:
            self._auto_hidden = should_tuck
            target = 1.0 if should_tuck else 0.0
            self.anim.animate(
                "intellihide",
                self._intellihide_progress,
                target,
                0.22,
                self._set_intellihide_progress,
                easing=ease_out_cubic,
            )
        return False

    def _set_intellihide_progress(self, val: float) -> None:
        self._intellihide_progress = max(0.0, min(1.0, val))
        self.area.queue_draw()

    # ---------------- Public Controls (used by IPC & clicks) ----------------

    def set_expanded(self, expand: bool, tab: Optional[str] = None) -> None:
        with self._lock:
            if tab and tab in TABS:
                self._active_tab = tab
            if expand == self._expanded:
                if expand:
                    # Cancel any leftover collapse/fade state and show requested tab immediately.
                    self._transition_gen += 1
                    self._content_alpha = 1.0
                    self._expand_progress = 1.0
                    self._auto_hidden = False
                    self._intellihide_progress = 0.0
                    self._reset_auto_collapse()
                    self.area.queue_draw()
                return
            self._expanded = expand
            self._transition_gen += 1
            gen = self._transition_gen
        self.set_accept_focus(expand)
        # Always cancel superseded transition tweens so stale callbacks cannot win.
        self.anim.cancel("expand")
        self.anim.cancel("content")

        if expand:
            if not self.get_visible():
                self.show_all()
            if self._auto_hidden or self._intellihide_progress > 0.0:
                self.anim.cancel("intellihide")
                self._auto_hidden = False
                self._intellihide_progress = 0.0
            self._update_window_geometry()
            self._content_alpha = 0.0
            self.anim.animate(
                "expand",
                self._expand_progress,
                1.0,
                0.34,
                lambda v, g=gen: self._on_expand_step(v, g),
                easing=lambda t: ease_out_back(t, 0.72),
                on_done=lambda g=gen: self._on_expand_done(g),
            )
            self.anim.animate(
                "content",
                0.0,
                1.0,
                0.24,
                lambda v, g=gen: self._on_content_fade(v, g),
                easing=ease_out_cubic,
            )
            self._reset_auto_collapse()
        else:
            self._cancel_auto_collapse()
            self.anim.animate(
                "expand",
                self._expand_progress,
                0.0,
                0.26,
                lambda v, g=gen: self._on_expand_step(v, g),
                easing=ease_in_out_cubic,
                on_done=lambda g=gen: self._on_collapse_done(g),
            )
            self.anim.animate(
                "content",
                self._content_alpha,
                0.0,
                0.14,
                lambda v, g=gen: self._on_content_fade(v, g),
                easing=ease_out_cubic,
            )

    def toggle_expanded(self) -> None:
        self.set_expanded(not self._expanded)

    def push_notification(
        self,
        title: str,
        body: str = "",
        kind: str = "info",
        duration_ms: Optional[int] = None,
        progress: Optional[float] = None,
    ) -> None:
        if not self.config_mgr.get("dynamic_island", "notifications_enabled", True):
            return
        self.notif_mgr.push(title=title, body=body, kind=kind, duration_ms=duration_ms, progress=progress)
        self._update_window_geometry()
        self.area.queue_draw()

    def reload_config(self) -> None:
        self.config_mgr.load()
        self.anim.enabled = bool(self.config_mgr.get("dynamic_island", "animations_enabled", True))
        self.anim.speed = float(self.config_mgr.get("dynamic_island", "animation_speed", 1.0))
        self.notif_mgr.default_duration_ms = int(
            self.config_mgr.get("dynamic_island", "notification_duration_ms", 3200)
        )
        self._update_window_geometry()
        self.area.queue_draw()

    def get_status(self) -> Dict[str, object]:
        with self._lock:
            return {
                "ok": True,
                "expanded": self._expanded,
                "tab": self._active_tab,
                "composited": self._has_rgba,
                "cpu": self._sys.cpu_percent,
                "ram": self._sys.ram_percent,
                "temp_c": self._sys.cpu_temp_c,
                "net_connected": self._net.connected,
                "net_iface": self._net.interface,
                "bat_present": self._bat.present,
                "bat_percent": self._bat.percent,
                "audio_available": self._audio.available,
                "audio_vol": self._audio.volume_percent,
                "media_available": self._media.available,
                "media_status": self._media.status,
            }

    # ---------------- Animation callbacks ----------------

    def _on_expand_step(self, value: float, gen: Optional[int] = None) -> None:
        if gen is not None and gen != self._transition_gen:
            return
        self._expand_progress = value
        self.area.queue_draw()

    def _on_content_fade(self, value: float, gen: Optional[int] = None) -> None:
        if gen is not None and gen != self._transition_gen:
            return
        self._content_alpha = max(0.0, min(1.0, value))
        self.area.queue_draw()

    def _on_expand_done(self, gen: Optional[int] = None) -> None:
        if gen is not None and gen != self._transition_gen:
            return
        self._expand_progress = 1.0
        self._content_alpha = 1.0
        self.area.queue_draw()

    def _on_collapse_done(self, gen: Optional[int] = None) -> None:
        if gen is not None and gen != self._transition_gen:
            return
        self._expand_progress = 0.0
        self._content_alpha = 1.0
        self._update_window_geometry()
        self.area.queue_draw()

    def _reset_auto_collapse(self) -> None:
        self._cancel_auto_collapse()
        secs = int(self.config_mgr.get("dynamic_island", "auto_collapse_seconds", 0))
        if secs > 0 and self._expanded:
            self._auto_collapse_id = GLib.timeout_add_seconds(secs, self._auto_collapse_cb)

    def _cancel_auto_collapse(self) -> None:
        if self._auto_collapse_id is not None:
            GLib.source_remove(self._auto_collapse_id)
            self._auto_collapse_id = None

    def _auto_collapse_cb(self) -> bool:
        self._auto_collapse_id = None
        if self._expanded and not self._hovered:
            self.set_expanded(False)
        return False

    # ---------------- Polling & Timers ----------------

    def _poll_once(self, emit_events: bool = True) -> None:
        sys_s = self.sys_mon.read()
        net_s = self.net_mon.read()
        bat_s = self.bat_mon.read()
        bt_s = self.bt_mon.read()
        aud_s = self.audio_mon.read()
        med_s = self.media_mon.read()

        with self._lock:
            self._sys = sys_s
            self._net = net_s
            self._bat = bat_s
            self._bt = bt_s
            # Avoid overwriting optimistic volume while user is actively dragging/scrolling.
            if not self._dragging_volume and time.monotonic() >= self._audio_override_until:
                self._audio = aud_s
            self._media = med_s

        if emit_events and self.config_mgr.get("dynamic_island", "notifications_enabled", True):
            # Battery plug/unplug & low battery alerts.
            if bat_s.present:
                if self._last_bat_plugged is not None and bat_s.plugged_in != self._last_bat_plugged:
                    msg = "Power Connected" if bat_s.plugged_in else "On Battery"
                    GLib.idle_add(self.push_notification, msg, f"{bat_s.percent:.0f}% · {bat_s.status}", "battery", 3000, bat_s.percent / 100.0)
                self._last_bat_plugged = bat_s.plugged_in
                thresh = int(self.config_mgr.get("dynamic_island", "notification_low_battery_threshold", 20))
                if not bat_s.plugged_in and bat_s.percent <= thresh and not self._last_low_bat_alert:
                    self._last_low_bat_alert = True
                    GLib.idle_add(self.push_notification, "Low Battery", f"{bat_s.percent:.0f}% remaining", "warning", 4500, bat_s.percent / 100.0)
                elif bat_s.plugged_in or bat_s.percent > thresh + 5:
                    self._last_low_bat_alert = False

            # Network connect/disconnect.
            if self._last_net_conn is not None and net_s.connected != self._last_net_conn:
                if net_s.connected:
                    label = net_s.ssid or net_s.interface or "Connected"
                    GLib.idle_add(self.push_notification, "Network Connected", label, "network", 2800, None)
                else:
                    GLib.idle_add(self.push_notification, "Network Offline", "No active connection", "warning", 2800, None)
            self._last_net_conn = net_s.connected

            # External volume change.
            if aud_s.available:
                if self._last_audio_vol is not None and (
                    aud_s.volume_percent != self._last_audio_vol or aud_s.muted != self._last_audio_muted
                ):
                    sub = "Muted" if aud_s.muted else f"{aud_s.volume_percent}% · {aud_s.output_device}"
                    GLib.idle_add(
                        self.push_notification,
                        "Audio Output",
                        sub,
                        "audio",
                        2000,
                        0.0 if aud_s.muted else aud_s.volume_percent / 100.0,
                    )
                self._last_audio_vol = aud_s.volume_percent
                self._last_audio_muted = aud_s.muted

        # Toggle equalizer animation timer only while media is actively playing.
        GLib.idle_add(self._sync_eq_timer, med_s.available and med_s.status == "Playing")
        if not self._auto_hidden or self._expanded:
            GLib.idle_add(self.area.queue_draw)

    def _poll_loop(self) -> None:
        first = True
        while self._poll_running:
            if not first:
                # Poll faster only when expanded; stay light (3.5s) while collapsed/tucked.
                interval = 2.5 if self._expanded else max(3.5, float(self.config_mgr.get("dynamic_island", "poll_interval_ms", 3500)) / 1000.0)
                time.sleep(interval)
            if not self._poll_running:
                break
            try:
                now = time.monotonic()
                slow_gap = 3.5 if self._expanded else 12.0
                if first or (now - self._last_slow_poll_ts) >= slow_gap:
                    self._poll_once(emit_events=not first)
                    self._last_slow_poll_ts = now
                else:
                    # Lightweight local proc/sysfs read only (zero subprocess spawns!).
                    sys_s = self.sys_mon.read()
                    with self._lock:
                        self._sys = sys_s
                    if not self._auto_hidden:
                        GLib.idle_add(self.area.queue_draw)
            except Exception as exc:
                logger.debug("Poll cycle error: %s", exc)
            first = False

    def _on_clock_tick(self) -> bool:
        if not self._expanded and self.notif_mgr.current() is None:
            w, _ = self._window_canvas_size()
            if abs(self.get_size()[0] - w) > 8:
                self._update_window_geometry()
        # Only redraw when visible clock text actually changes (saves ~98% idle Cairo redraws!).
        if self._auto_hidden and not self._expanded:
            return True
        now = datetime.now()
        show_sec = bool(self.config_mgr.get("dynamic_island", "show_seconds", False))
        cur_str = now.strftime("%H:%M:%S" if show_sec else "%H:%M")
        if cur_str != getattr(self, "_last_clock_str", ""):
            self._last_clock_str = cur_str
            self.area.queue_draw()
        return True

    def _sync_eq_timer(self, active: bool) -> bool:
        if active and self.anim.enabled and self._eq_id is None:
            self._eq_id = GLib.timeout_add(90, self._on_eq_tick)
        elif (not active or not self.anim.enabled) and self._eq_id is not None:
            GLib.source_remove(self._eq_id)
            self._eq_id = None
        return False

    def _on_eq_tick(self) -> bool:
        self._eq_phase += 0.18
        self.area.queue_draw()
        return True

    # ---------------- Events ----------------

    def _on_enter(self, _w, _ev) -> bool:
        self._hovered = True
        if self._auto_hidden:
            self._auto_hidden = False
            self.set_keep_above(True)
            self.anim.animate("intellihide", self._intellihide_progress, 0.0, 0.18, self._set_intellihide_progress, easing=ease_out_cubic)
        self.anim.animate("hover", self._hover_boost, 1.0, 0.18, lambda v: self._set_hover(v), easing=ease_out_cubic)
        # Synchronize: reveal bottom Liquid Glass dock at the exact same moment!
        broadcast_panel_visibility(True, source="dynamic_island")
        return False

    def _on_leave(self, _w, _ev) -> bool:
        self._hovered = False
        self.anim.animate("hover", self._hover_boost, 0.0, 0.22, lambda v: self._set_hover(v), easing=ease_out_cubic)
        broadcast_panel_visibility(False, source="dynamic_island")
        if self._expanded and self.config_mgr.get("dynamic_island", "collapse_on_leave", False):
            self.set_expanded(False)
        elif bool(self.config_mgr.get("dynamic_island", "intellihide", True)):
            GLib.timeout_add(700, lambda: (self._evaluate_intellihide(), False)[1])
        return False

    def _set_hover(self, v: float) -> None:
        self._hover_boost = v
        self.area.queue_draw()

    def _on_key_press(self, _w, ev) -> bool:
        if ev.keyval == Gdk.KEY_Escape and self._expanded:
            self.set_expanded(False)
            return True
        return False

    def _on_scroll(self, _w, ev) -> bool:
        with self._lock:
            avail = self._audio.available
            cur_vol = self._audio.volume_percent
            cur_muted = self._audio.muted
        if not avail:
            return False
        step = 5
        if ev.direction == Gdk.ScrollDirection.UP:
            new_vol = max(0, min(100, (0 if cur_muted else cur_vol) + step))
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            new_vol = max(0, min(100, cur_vol - step))
        else:
            return False
        self._apply_volume_async(new_vol)
        return True

    def _on_motion(self, _w, ev) -> bool:
        if self._dragging_volume and self._drag_slider_bounds is not None:
            sx, sw = self._drag_slider_bounds
            self._set_vol_from_x(ev.x, sx, sw)
            return True
        if self._dragging_window:
            dx = ev.x_root - self._drag_start_root[0]
            dy = ev.y_root - self._drag_start_root[1]
            if not self._drag_moved and (dx * dx + dy * dy) >= 36.0:
                self._drag_moved = True
            if self._drag_moved:
                nx = int(round(self._drag_start_win[0] + dx))
                ny = int(round(self._drag_start_win[1] + dy))
                self.move(nx, ny)
                win_w, _ = self._window_canvas_size()
                self._sync_top_strut(nx, ny, win_w)
            return True
        return False

    def _on_button_release(self, _w, ev) -> bool:
        if self._dragging_volume:
            self._dragging_volume = False
            self._drag_slider_bounds = None
            return True
        if self._dragging_window:
            was_drag = self._drag_moved
            self._dragging_window = False
            self._drag_moved = False
            if was_drag:
                wx, wy = self.get_position()
                self.config_mgr.set("dynamic_island", "pos_x", int(wx), autosave=False)
                self.config_mgr.set("dynamic_island", "pos_y", int(wy), autosave=True)
                self._last_strut_top = -1
                win_w, _ = self._window_canvas_size()
                self._sync_top_strut(wx, wy, win_w)
                return True
            # Treat short tap without drag as expand/collapse click.
            if ev.button == 1:
                if not self._expanded and self.notif_mgr.current() is not None:
                    self.notif_mgr.dismiss()
                    self._update_window_geometry()
                    self.area.queue_draw()
                else:
                    self.toggle_expanded()
                return True
        return False

    def _on_button_press(self, _w, ev) -> bool:
        if ev.button == 3:
            self._open_context_menu(ev)
            return True
        if ev.button == 2:
            # Middle-button drag always moves if unlocked.
            if not self.config_mgr.get("dynamic_island", "locked", False):
                self._dragging_window = True
                self._drag_moved = True
                self._drag_start_root = (ev.x_root, ev.y_root)
                self._drag_start_win = self.get_position()
                return True
            return False
        if ev.button != 1:
            return False

        # Alt+Left-drag moves from anywhere on the island.
        if (ev.state & Gdk.ModifierType.MOD1_MASK) and not self.config_mgr.get("dynamic_island", "locked", False):
            self._dragging_window = True
            self._drag_moved = True
            self._drag_start_root = (ev.x_root, ev.y_root)
            self._drag_start_win = self.get_position()
            return True

        # Check interactive hit regions first.
        for hr in reversed(self._hit_regions):
            if hr.contains(ev.x, ev.y):
                hr.action(ev.x, ev.y)
                return True

        # Inside pill body: start potential drag (or toggle on release if short click).
        pill_x, pill_y, pill_w, pill_h, _ = self._pill_rect()
        if pill_x <= ev.x <= pill_x + pill_w and pill_y <= ev.y <= pill_y + pill_h:
            if not self.config_mgr.get("dynamic_island", "locked", False):
                self._dragging_window = True
                self._drag_moved = False
                self._drag_start_root = (ev.x_root, ev.y_root)
                self._drag_start_win = self.get_position()
                return True
            if not self._expanded and self.notif_mgr.current() is not None:
                self.notif_mgr.dismiss()
                self._update_window_geometry()
                self.area.queue_draw()
            else:
                self.toggle_expanded()
            return True
        return False

    def _open_context_menu(self, ev) -> None:
        locked = bool(self.config_mgr.get("dynamic_island", "locked", False))
        strut_on = bool(self.config_mgr.get("dynamic_island", "reserve_strut", False))
        ih_on = bool(self.config_mgr.get("dynamic_island", "intellihide", True))
        menu = Gtk.Menu()
        items = [
            ("Collapse" if self._expanded else "Expand Island", self.toggle_expanded),
            ("✓ Intelligent Auto-Hide" if ih_on else "Intelligent Auto-Hide", self._toggle_intellihide),
            ("Snap to Top Center", self.snap_to_top_center),
            ("Unlock Position" if locked else "Lock Position", self._toggle_lock_position),
            ("✓ Reserve Top Space" if strut_on else "Reserve Top Space", self._toggle_reserve_strut),
            ("Open Settings…", self._launch_settings),
            ("Reload Config", self.reload_config),
            ("Quit Dynamic Island", self._quit_app),
        ]
        for label, cb in items:
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda _m, fn=cb: fn())
            menu.append(mi)
        menu.show_all()
        menu.popup_at_pointer(ev)

    def _launch_settings(self) -> None:
        try:
            subprocess.Popen(
                [sys.executable, "-m", "settings_app.main"],
                cwd=str(PROJECT_ROOT),
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            logger.error("Could not launch Settings app: %s", exc)

    def _quit_app(self) -> None:
        if self._on_quit:
            self._on_quit()
        else:
            Gtk.main_quit()

    def _on_destroy(self, *_args) -> None:
        self._poll_running = False
        self.anim.stop_all()
        if self._clock_id:
            GLib.source_remove(self._clock_id)
            self._clock_id = 0
        if self._eq_id:
            GLib.source_remove(self._eq_id)
            self._eq_id = None

    # ---------------- Geometry & Rendering ----------------

    def _pill_rect(self) -> Tuple[float, float, float, float, float]:
        alloc = self.area.get_allocation()
        pw, ph, pr = self._current_pill_size()
        px = (alloc.width - pw) / 2.0
        py = 12.0  # Leave clean top shadow & spring overshoot room.
        return px, py, pw, ph, pr

    def _on_draw(self, _widget, cr: cairo.Context) -> bool:
        self._hit_regions.clear()
        alloc = self.area.get_allocation()

        # Clear window canvas to full transparency.
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.0)
        cr.rectangle(0, 0, alloc.width, alloc.height)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)

        px, py, pw, ph, pr = self._pill_rect()
        # Intelligent auto-hide tucked mode: ultra-slim top-center hover pill with generous 10px edge trigger.
        if self._intellihide_progress > 0.02 and not self._expanded:
            tuck = self._intellihide_progress
            if tuck >= 0.92:
                hx_w = 148.0
                hx = (alloc.width - hx_w) / 2.0
                hy = 0.0
                hh = 5.0
                # Generous invisible hover trigger across the top center (never touches right Close/Min/Max buttons).
                self._sync_input_shape(0.0, 0.0, float(alloc.width), 10.0)
                rounded_rect(cr, hx, hy, hx_w, hh, 3.0)
                cr.set_source_rgba(0.92, 0.95, 1.0, 0.40)
                cr.fill()
                return True
            py = lerp(py, -ph + 5.0, tuck)
            self._sync_input_shape(px, max(0.0, py), pw, max(6.0, ph + min(0.0, py)))
        else:
            self._sync_input_shape(px, py, pw, ph)
        cfg = self.config_mgr
        opacity = float(cfg.get("dynamic_island", "opacity", 0.90))
        if not self._has_rgba:
            opacity = max(opacity, 0.97)
        tint = str(cfg.get("dynamic_island", "glass_tint", "#0B0D12"))
        border_op = float(cfg.get("dynamic_island", "border_opacity", 0.16))
        shadow_on = bool(cfg.get("effects", "shadows_enabled", True))
        accent_hex = str(cfg.get("appearance", "accent_color", "#5B9BFF"))
        rim_hex = str(cfg.get("appearance", "rim_color", "#DCE8FF"))
        accent = hex_to_rgba(accent_hex, 1.0)
        font_family = str(cfg.get("appearance", "font_family", "Inter"))

        draw_glass_surface(
            cr,
            px,
            py,
            pw,
            ph,
            pr,
            tint_hex=tint,
            opacity=opacity,
            border_opacity=border_op,
            shadow_enabled=shadow_on,
            hover_boost=self._hover_boost,
            rim_hex=rim_hex,
        )

        # Clip content cleanly inside the pill.
        cr.save()
        rounded_rect(cr, px + 1, py + 1, pw - 2, ph - 2, max(2.0, pr - 1))
        cr.clip()

        with self._lock:
            sys_s = self._sys
            net_s = self._net
            bat_s = self._bat
            aud_s = self._audio
            med_s = self._media

        if self._expand_progress < 0.28:
            notif = self.notif_mgr.current()
            if notif is not None:
                self._draw_notification(cr, px, py, pw, ph, notif, accent, font_family)
            else:
                self._draw_collapsed(cr, px, py, pw, ph, net_s, bat_s, aud_s, med_s, accent, font_family)
        else:
            cr.push_group()
            self._draw_expanded(cr, px, py, pw, ph, sys_s, net_s, bat_s, aud_s, med_s, accent, font_family)
            cr.pop_group_to_source()
            cr.paint_with_alpha(max(0.0, min(1.0, self._content_alpha)))

        cr.restore()
        return True

    def _draw_collapsed(
        self,
        cr: cairo.Context,
        x: float,
        y: float,
        w: float,
        h: float,
        net: NetworkStats,
        bat: BatteryStats,
        aud: AudioStats,
        med: MediaInfo,
        accent: Tuple[float, float, float, float],
        font_family: str,
    ) -> None:
        cfg = self.config_mgr
        cy = y + h / 2.0
        pad_x = 15.0
        now = datetime.now()
        fmt = "%H:%M:%S" if cfg.get("dynamic_island", "show_seconds", False) else (
            "%H:%M" if cfg.get("dynamic_island", "use_24h_clock", False) else "%-I:%M %p"
        )
        time_str = now.strftime(fmt)
        date_str = now.strftime("%a %b %-d")

        # Left side: live time + date (or subtle media equalizer when playing).
        lx = x + pad_x
        if cfg.get("dynamic_island", "show_media_pill", True) and med.available and med.status == "Playing":
            draw_equalizer(cr, lx, cy - 7, 14, self._eq_phase, True, accent)
            lx += 24.0

        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(14.0)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.96)
        te = cr.text_extents(time_str)
        cr.move_to(lx, cy + te.height / 2.0 - 0.5)
        cr.show_text(time_str)
        lx += te.x_advance + 10.0

        if cfg.get("dynamic_island", "show_date", True):
            # Subtle divider dot.
            cr.new_sub_path()
            cr.arc(lx - 3.5, cy, 1.5, 0, 2 * math.pi)
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.32)
            cr.fill()
            lx += 3.0
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(11.8)
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.65)
            de = cr.text_extents(date_str)
            cr.move_to(lx, cy + de.height / 2.0 - 0.5)
            cr.show_text(date_str)

        # Right side: battery %, audio, Wi-Fi icons (drawn right-to-left).
        rx = x + w - pad_x
        if cfg.get("dynamic_island", "show_battery", True):
            if bat.present:
                bat_w, bat_h = 24.0, 12.0
                draw_battery_icon(cr, rx - bat_w, cy - bat_h / 2.0, bat_w, bat_h, bat.percent, bat.charging, True)
                rx -= bat_w + 6.0
                pct_str = f"{bat.percent:.0f}%"
                cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(11.2)
                pe = cr.text_extents(pct_str)
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.88 if not bat.charging else 0.96)
                cr.move_to(rx - pe.x_advance, cy + pe.height / 2.0 - 0.5)
                cr.show_text(pct_str)
                rx -= pe.x_advance + 10.0
            else:
                draw_battery_icon(cr, rx - 18.0, cy - 6.0, 18.0, 12.0, 100.0, False, False)
                rx -= 24.0

        if cfg.get("dynamic_island", "show_audio", True):
            vol_txt = "Mute" if aud.muted else (f"{aud.volume_percent}%" if aud.available else "--")
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(10.6)
            ve = cr.text_extents(vol_txt)
            cr.set_source_rgba(1.0, 0.45, 0.40, 0.92) if aud.muted else cr.set_source_rgba(1.0, 1.0, 1.0, 0.84)
            cr.move_to(rx - ve.x_advance, cy + ve.height / 2.0 - 0.5)
            cr.show_text(vol_txt)
            vol_right = rx
            rx -= ve.x_advance + 5.0
            draw_audio_icon(cr, rx - 7.5, cy, 14.5, aud.volume_percent, aud.muted, aud.available)
            rx -= 16.0
            self._hit_regions.append(
                HitRegion("collapsed_mute", rx - 4.0, y + 4.0, (vol_right - rx) + 8.0, h - 8.0, lambda *_: self._toggle_mute())
            )
            rx -= 10.0

        if cfg.get("dynamic_island", "show_wifi", True):
            draw_wifi_icon(
                cr,
                rx - 8.0,
                cy,
                16.0,
                net.connected,
                net.signal_percent,
                is_ethernet=(net.connection_type == "ethernet"),
            )
            rx -= 24.0

        with self._lock:
            bt_s = self._bt
        if bt_s.available:
            draw_bluetooth_icon(cr, rx - 6.0, cy, 14.0, bt_s.powered, bool(bt_s.connected_device))

    def _draw_notification(
        self,
        cr: cairo.Context,
        x: float,
        y: float,
        w: float,
        h: float,
        notif,
        accent: Tuple[float, float, float, float],
        font_family: str,
    ) -> None:
        cy = y + h / 2.0
        badge_colors = {
            "battery": (0.19, 0.82, 0.35, 1.0),
            "warning": (1.0, 0.36, 0.28, 1.0),
            "audio": accent,
            "network": (0.20, 0.78, 0.98, 1.0),
            "media": (0.75, 0.35, 0.95, 1.0),
            "info": accent,
        }
        col = badge_colors.get(notif.kind, accent)

        # Left glowing badge circle
        cr.new_sub_path()
        cr.arc(x + 28, cy, 13, 0, 2 * math.pi)
        cr.set_source_rgba(col[0], col[1], col[2], 0.22)
        cr.fill()
        cr.new_sub_path()
        cr.arc(x + 28, cy, 5.5, 0, 2 * math.pi)
        cr.set_source_rgba(*col)
        cr.fill()

        # Title + body
        tx = x + 52
        max_tw = w - 76 - (96 if notif.progress is not None else 0)
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12.8)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.96)
        title = ellipsize(cr, notif.title, max_tw)
        cr.move_to(tx, cy - (3.5 if notif.body else -4.5))
        cr.show_text(title)

        if notif.body:
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(10.8)
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.65)
            body = ellipsize(cr, notif.body, max_tw)
            cr.move_to(tx, cy + 12.5)
            cr.show_text(body)

        if notif.progress is not None:
            draw_progress_bar(cr, x + w - 108, cy - 3.5, 86, 7.0, notif.progress, col)

        # Bottom subtle expiry bar
        ratio = self.notif_mgr.remaining_ratio()
        draw_progress_bar(cr, x + 22, y + h - 4.0, w - 44, 2.0, ratio, (col[0], col[1], col[2], 0.72))

    def _draw_expanded(
        self,
        cr: cairo.Context,
        x: float,
        y: float,
        w: float,
        h: float,
        sys_s: SystemStats,
        net: NetworkStats,
        bat: BatteryStats,
        aud: AudioStats,
        med: MediaInfo,
        accent: Tuple[float, float, float, float],
        font_family: str,
    ) -> None:
        pad = 18.0
        # --- Header: large clock + weekday/date + settings + collapse ---
        now = datetime.now()
        fmt = "%H:%M" if self.config_mgr.get("dynamic_island", "use_24h_clock", False) else "%-I:%M"
        time_txt = now.strftime(fmt)
        ampm = "" if self.config_mgr.get("dynamic_island", "use_24h_clock", False) else now.strftime(" %p")
        date_txt = now.strftime("%A, %B %-d")

        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(24.0)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.98)
        cr.move_to(x + pad, y + 36)
        cr.show_text(time_txt)
        tw = cr.text_extents(time_txt).x_advance

        if ampm:
            cr.set_font_size(11.5)
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.60)
            cr.move_to(x + pad + tw, y + 34)
            cr.show_text(ampm)

        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11.8)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.62)
        cr.move_to(x + pad, y + 54)
        cr.show_text(date_txt)

        # Header right buttons: Settings gear & Collapse button
        btn_y = y + 18
        collapse_x = x + w - pad - 28
        settings_x = collapse_x - 34

        # Settings button
        rounded_rect(cr, settings_x, btn_y, 28, 28, 9)
        cr.set_source_rgba(1, 1, 1, 0.08)
        cr.fill()
        draw_settings_gear(cr, settings_x + 14, btn_y + 14, 7.2, (1, 1, 1, 0.85))
        self._hit_regions.append(HitRegion("settings", settings_x, btn_y, 28, 28, lambda *_: self._launch_settings()))

        # Collapse chevron button
        rounded_rect(cr, collapse_x, btn_y, 28, 28, 9)
        cr.set_source_rgba(1, 1, 1, 0.08)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.86)
        cr.set_line_width(1.6)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(collapse_x + 9, btn_y + 16)
        cr.line_to(collapse_x + 14, btn_y + 11)
        cr.line_to(collapse_x + 19, btn_y + 16)
        cr.stroke()
        self._hit_regions.append(HitRegion("collapse", collapse_x, btn_y, 28, 28, lambda *_: self.set_expanded(False)))

        # Segmented Pill Tabs centered in header
        tab_w = 72.0
        tab_h = 26.0
        tabs_total_w = tab_w * len(TABS) + 6.0
        tabs_x = x + w - pad - 76 - tabs_total_w
        if tabs_x < x + 190:
            # Place below header on narrow widths.
            tabs_x = x + pad
            tabs_y = y + 62
            content_y = y + 100
        else:
            tabs_y = btn_y + 1
            content_y = y + 68

        rounded_rect(cr, tabs_x, tabs_y, tabs_total_w, tab_h, 13)
        cr.set_source_rgba(1, 1, 1, 0.06)
        cr.fill()
        for i, tab in enumerate(TABS):
            tx = tabs_x + 3 + i * tab_w
            active = tab == self._active_tab
            if active:
                rounded_rect(cr, tx, tabs_y + 2, tab_w, tab_h - 4, 11)
                cr.set_source_rgba(accent[0], accent[1], accent[2], 0.88)
                cr.fill()
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if active else cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(10.8)
            label = tab.capitalize()
            ext = cr.text_extents(label)
            cr.set_source_rgba(1, 1, 1, 0.98 if active else 0.65)
            cr.move_to(tx + (tab_w - ext.width) / 2.0 - ext.x_bearing, tabs_y + 17)
            cr.show_text(label)
            self._hit_regions.append(
                HitRegion(
                    f"tab_{tab}",
                    tx,
                    tabs_y,
                    tab_w,
                    tab_h,
                    lambda _x, _y, t=tab: self._switch_tab(t),
                )
            )

        content_h = h - (content_y - y) - pad
        cx = x + pad
        cw = w - pad * 2

        if self._active_tab == "overview":
            # Reserve compact Control Center quick-toggles row along the bottom of Overview.
            qc_h = 44.0
            self._draw_tab_overview(cr, cx, content_y, cw, content_h - qc_h - 10.0, sys_s, net, bat, aud, med, accent, font_family)
            self._draw_quick_controls(cr, cx, content_y + content_h - qc_h, cw, qc_h, net, accent, font_family)
        elif self._active_tab == "system":
            self._draw_tab_system(cr, cx, content_y, cw, content_h, sys_s, bat, accent, font_family)
        elif self._active_tab == "network":
            self._draw_tab_network(cr, cx, content_y, cw, content_h, net, accent, font_family)
        else:
            self._draw_tab_media(cr, cx, content_y, cw, content_h, aud, med, accent, font_family)

    def _switch_tab(self, tab: str) -> None:
        with self._lock:
            if tab in TABS:
                self._active_tab = tab
        self._content_alpha = 1.0
        self._reset_auto_collapse()
        self.area.queue_draw()

    def _draw_tab_overview(
        self, cr, x, y, w, h, sys_s, net, bat, aud, med, accent, font_family
    ) -> None:
        gap = 12.0
        top_h = h * 0.57
        bot_h = h - top_h - gap
        left_w = w * 0.56
        right_w = w - left_w - gap

        # Card 1: System Rings (CPU / RAM / Disk)
        draw_glass_card(cr, x, y, left_w, top_h, 16)
        self._card_title(cr, x + 14, y + 21, "SYSTEM", font_family)
        if sys_s.cpu_temp_c is not None:
            t_str = f"{sys_s.cpu_temp_c:.0f}°C"
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(10.5)
            te = cr.text_extents(t_str)
            cr.set_source_rgba(1.0, 0.72, 0.25, 0.92)
            cr.move_to(x + left_w - 14 - te.width, y + 21)
            cr.show_text(t_str)

        ring_r = min(30.0, (top_h - 46) / 2.2)
        ring_y = y + 32 + (top_h - 38) / 2.0
        spacing = left_w / 3.0
        draw_ring_gauge(cr, x + spacing * 0.5, ring_y, ring_r, 5.2, sys_s.cpu_percent, accent, f"{sys_s.cpu_percent:.0f}%", "CPU", font_family)
        draw_ring_gauge(cr, x + spacing * 1.5, ring_y, ring_r, 5.2, sys_s.ram_percent, (0.20, 0.82, 0.50, 1.0), f"{sys_s.ram_percent:.0f}%", "RAM", font_family)
        draw_ring_gauge(cr, x + spacing * 2.5, ring_y, ring_r, 5.2, sys_s.disk_percent, (0.72, 0.44, 1.0, 1.0), f"{sys_s.disk_percent:.0f}%", "DISK", font_family)

        # Card 2: Network & Battery summary
        nx = x + left_w + gap
        draw_glass_card(cr, nx, y, right_w, top_h, 16)
        self._card_title(cr, nx + 14, y + 21, "NETWORK & POWER", font_family)
        draw_wifi_icon(cr, nx + 24, y + 48, 16, net.connected, net.signal_percent, is_ethernet=(net.connection_type == "ethernet"))
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12.2)
        cr.set_source_rgba(1, 1, 1, 0.94)
        net_label = net.ssid if net.ssid else (net.interface if net.connected else "Disconnected")
        cr.move_to(nx + 42, y + 52)
        cr.show_text(ellipsize(cr, net_label, right_w - 58))

        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.5)
        cr.set_source_rgba(1, 1, 1, 0.60)
        cr.move_to(nx + 14, y + 74)
        cr.show_text(f"↓ {format_speed(net.rx_bytes_per_sec)}   ↑ {format_speed(net.tx_bytes_per_sec)}")

        # Battery row inside same card
        bat_y = y + top_h - 32
        draw_battery_icon(cr, nx + 14, bat_y, 26, 13, bat.percent, bat.charging, bat.present)
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.6)
        cr.set_source_rgba(1, 1, 1, 0.92)
        if bat.present:
            btxt = f"{bat.percent:.0f}% · {bat.status}"
            if bat.time_remaining_str:
                btxt += f" ({bat.time_remaining_str})"
        else:
            btxt = "AC Power (Desktop)"
        cr.move_to(nx + 48, bat_y + 10.5)
        cr.show_text(ellipsize(cr, btxt, right_w - 60))

        # Bottom Row: Audio Slider Card (left) + Media Mini Card (right)
        by = y + top_h + gap
        aud_w = w * 0.46
        med_w = w - aud_w - gap

        draw_glass_card(cr, x, by, aud_w, bot_h, 16)
        self._card_title(cr, x + 14, by + 21, "AUDIO", font_family)
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.0)
        cr.set_source_rgba(1, 1, 1, 0.85)
        vtxt = "Muted" if aud.muted else (f"{aud.volume_percent}%" if aud.available else "N/A")
        ve = cr.text_extents(vtxt)
        cr.move_to(x + aud_w - 14 - ve.width, by + 21)
        cr.show_text(vtxt)

        draw_audio_icon(cr, x + 24, by + bot_h * 0.60, 17, aud.volume_percent, aud.muted, aud.available)
        self._hit_regions.append(HitRegion("mute", x + 10, by + bot_h * 0.40, 28, 32, lambda *_: self._toggle_mute()))

        sl_x, sl_y, sl_w, sl_h = x + 46, by + bot_h * 0.60 - 4, aud_w - 62, 8.0
        vol_ratio = 0.0 if (aud.muted or not aud.available) else min(1.0, aud.volume_percent / 100.0)
        draw_progress_bar(cr, sl_x, sl_y, sl_w, sl_h, vol_ratio, accent, knob=aud.available)
        self._hit_regions.append(
            HitRegion("volume_slider", sl_x - 4, sl_y - 12, sl_w + 8, sl_h + 24, lambda mx, _my, sx=sl_x, sw=sl_w: self._set_vol_from_x(mx, sx, sw))
        )

        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(9.8)
        cr.set_source_rgba(1, 1, 1, 0.52)
        cr.move_to(x + 14, by + bot_h - 11)
        cr.show_text(ellipsize(cr, aud.output_device, aud_w - 28))

        # Media Mini Card
        mx = x + aud_w + gap
        draw_glass_card(cr, mx, by, med_w, bot_h, 16, highlight=med.available and med.status == "Playing")
        self._card_title(cr, mx + 14, by + 21, med.player_name.upper() if med.available else "MEDIA", font_family)
        if med.available:
            draw_equalizer(cr, mx + med_w - 34, by + 11, 12, self._eq_phase, med.status == "Playing", accent)
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(12.2)
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.move_to(mx + 14, by + 46)
            cr.show_text(ellipsize(cr, med.title or "Unknown Title", med_w - 110))
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(10.5)
            cr.set_source_rgba(1, 1, 1, 0.60)
            cr.move_to(mx + 14, by + 64)
            cr.show_text(ellipsize(cr, med.artist or med.status, med_w - 110))

            bc_y = by + bot_h * 0.60
            bx_play = mx + med_w - 50
            draw_media_button(cr, "prev", bx_play - 28, bc_y, 15, (1, 1, 1, 0.85))
            draw_media_button(cr, "pause" if med.status == "Playing" else "play", bx_play, bc_y, 18, (1, 1, 1, 0.98))
            draw_media_button(cr, "next", bx_play + 28, bc_y, 15, (1, 1, 1, 0.85))
            self._hit_regions.append(HitRegion("m_prev", bx_play - 40, bc_y - 16, 24, 32, lambda *_: self._media_action("prev")))
            self._hit_regions.append(HitRegion("m_play", bx_play - 14, bc_y - 16, 28, 32, lambda *_: self._media_action("play")))
            self._hit_regions.append(HitRegion("m_next", bx_play + 16, bc_y - 16, 24, 32, lambda *_: self._media_action("next")))
        else:
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(11.4)
            cr.set_source_rgba(1, 1, 1, 0.50)
            cr.move_to(mx + 14, by + bot_h * 0.60 + 4)
            cr.show_text("Nothing playing · MPRIS2 ready")

    def _draw_tab_system(self, cr, x, y, w, h, sys_s, bat, accent, font_family) -> None:
        gap = 12.0
        left_w = (w - gap) * 0.5
        right_w = w - left_w - gap
        # Left card: CPU history
        draw_glass_card(cr, x, y, left_w, h * 0.66, 16)
        self._card_title(cr, x + 14, y + 21, f"CPU USAGE · {sys_s.cpu_cores} CORES", font_family)
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(22)
        cr.set_source_rgba(1, 1, 1, 0.96)
        cr.move_to(x + 14, y + 48)
        cr.show_text(f"{sys_s.cpu_percent:.1f}%")
        if sys_s.cpu_temp_c is not None:
            cr.set_font_size(11.5)
            cr.set_source_rgba(1.0, 0.72, 0.25, 0.92)
            cr.move_to(x + left_w - 64, y + 46)
            cr.show_text(f"{sys_s.cpu_temp_c:.1f}°C")
        draw_sparkline(cr, x + 14, y + 60, left_w - 28, h * 0.66 - 76, sys_s.cpu_history, accent)

        # Right card: RAM history
        rx = x + left_w + gap
        draw_glass_card(cr, rx, y, right_w, h * 0.66, 16)
        self._card_title(cr, rx + 14, y + 21, "MEMORY", font_family)
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(22)
        cr.set_source_rgba(1, 1, 1, 0.96)
        cr.move_to(rx + 14, y + 48)
        cr.show_text(f"{sys_s.ram_percent:.1f}%")
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.5)
        cr.set_source_rgba(1, 1, 1, 0.58)
        cr.move_to(rx + right_w - 110, y + 46)
        cr.show_text(f"{sys_s.ram_used_gb:.1f}/{sys_s.ram_total_gb:.1f} GB")
        draw_sparkline(cr, rx + 14, y + 60, right_w - 28, h * 0.66 - 76, sys_s.ram_history, (0.20, 0.82, 0.50, 1.0))

        # Bottom wide card: Disk + Load + Power
        by = y + h * 0.66 + gap
        bh = h - h * 0.66 - gap
        draw_glass_card(cr, x, by, w, bh, 16)
        self._card_title(cr, x + 14, by + 20, "STORAGE & LOAD", font_family)
        draw_progress_bar(cr, x + 14, by + 32, w * 0.55, 8.0, sys_s.disk_percent / 100.0, (0.72, 0.44, 1.0, 1.0))
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.6)
        cr.set_source_rgba(1, 1, 1, 0.72)
        cr.move_to(x + 14, by + 56)
        cr.show_text(f"Root (/): {sys_s.disk_used_gb:.1f} GB used of {sys_s.disk_total_gb:.1f} GB ({sys_s.disk_percent:.0f}%)")
        cr.move_to(x + w * 0.62, by + 40)
        cr.show_text(f"Load avg (1m): {sys_s.load_avg_1m:.2f}")
        cr.move_to(x + w * 0.62, by + 56)
        bat_txt = f"Battery: {bat.percent:.0f}% ({bat.status})" if bat.present else "Power: AC Desktop"
        cr.show_text(bat_txt)

    def _draw_tab_network(self, cr, x, y, w, h, net, accent, font_family) -> None:
        draw_glass_card(cr, x, y, w, h * 0.56, 16)
        self._card_title(cr, x + 14, y + 22, "CONNECTION DETAILS", font_family)
        draw_wifi_icon(cr, x + 36, y + 66, 28, net.connected, net.signal_percent, is_ethernet=(net.connection_type == "ethernet"))
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(18)
        cr.set_source_rgba(1, 1, 1, 0.96)
        title = net.ssid or (f"{net.connection_type.title()} ({net.interface})" if net.connected else "Disconnected")
        cr.move_to(x + 68, y + 60)
        cr.show_text(ellipsize(cr, title, w - 96))
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11.5)
        cr.set_source_rgba(1, 1, 1, 0.62)
        cr.move_to(x + 68, y + 80)
        sig_txt = f" · Signal {net.signal_percent}%" if net.signal_percent is not None else ""
        cr.show_text(f"Interface: {net.interface or 'none'}{sig_txt}")
        cr.move_to(x + 68, y + 98)
        cr.show_text(f"Local IP: {net.ip_address or 'unavailable'}")

        gap = 12.0
        by = y + h * 0.56 + gap
        bh = h - h * 0.56 - gap
        cw = (w - gap) / 2.0
        draw_glass_card(cr, x, by, cw, bh, 16)
        self._card_title(cr, x + 14, by + 22, "DOWNLOAD SPEED", font_family)
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(24)
        cr.set_source_rgba(0.20, 0.82, 0.50, 0.96)
        cr.move_to(x + 14, by + bh * 0.68)
        cr.show_text(f"↓ {format_speed(net.rx_bytes_per_sec)}")

        draw_glass_card(cr, x + cw + gap, by, cw, bh, 16)
        self._card_title(cr, x + cw + gap + 14, by + 22, "UPLOAD SPEED", font_family)
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(24)
        cr.set_source_rgba(*accent)
        cr.move_to(x + cw + gap + 14, by + bh * 0.68)
        cr.show_text(f"↑ {format_speed(net.tx_bytes_per_sec)}")

        # Quick action buttons in top-right of Network card
        with self._lock:
            bt_s = self._bt
        bt_label = f"BT: {'On' if bt_s.powered else 'Off'}" if bt_s.available else "BT: N/A"
        for idx, (label, fn) in enumerate((
            ("Manage Wi-Fi", lambda: self._launch_cmd(["nm-connection-editor"])),
            (bt_label, self._toggle_bluetooth),
            ("BT Devices", lambda: self._launch_cmd(["blueman-manager"])),
        )):
            bx = x + w - 16 - (3 - idx) * 98 + 8
            bw = 90.0
            bh_btn = 26.0
            by_btn = y + 16
            rounded_rect(cr, bx, by_btn, bw, bh_btn, 9)
            active_bt = idx == 1 and bt_s.powered
            cr.set_source_rgba(*(
                (accent[0], accent[1], accent[2], 0.72) if active_bt else (1.0, 1.0, 1.0, 0.10)
            ))
            cr.fill()
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(10.0)
            ext = cr.text_extents(label)
            cr.set_source_rgba(1, 1, 1, 0.94)
            cr.move_to(bx + (bw - ext.width) / 2.0 - ext.x_bearing, by_btn + 17)
            cr.show_text(label)
            self._hit_regions.append(HitRegion(f"net_btn_{idx}", bx, by_btn, bw, bh_btn, lambda _x, _y, f=fn: f()))

    def _draw_tab_media(self, cr, x, y, w, h, aud, med, accent, font_family) -> None:
        gap = 12.0
        top_h = h * 0.58
        draw_glass_card(cr, x, y, w, top_h, 16, highlight=med.available and med.status == "Playing")
        art_sz = top_h - 32
        rounded_rect(cr, x + 16, y + 16, art_sz, art_sz, 14)
        ag = cairo.LinearGradient(x + 16, y + 16, x + 16 + art_sz, y + 16 + art_sz)
        ag.add_color_stop_rgba(0, accent[0], accent[1], accent[2], 0.85)
        ag.add_color_stop_rgba(1, 0.45, 0.18, 0.78, 0.85)
        cr.set_source(ag)
        cr.fill()
        draw_equalizer(cr, x + 16 + art_sz / 2 - 9, y + 16 + art_sz / 2 - 14, 28, self._eq_phase, med.status == "Playing", (1, 1, 1, 0.94))

        tx = x + 32 + art_sz
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(16)
        cr.set_source_rgba(1, 1, 1, 0.96)
        cr.move_to(tx, y + 40)
        cr.show_text(ellipsize(cr, med.title if med.available else "No Active Media", w - (tx - x) - 20))
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(12)
        cr.set_source_rgba(1, 1, 1, 0.65)
        cr.move_to(tx, y + 60)
        sub = f"{med.artist} · {med.player_name}" if med.available and med.artist else (med.player_name or "Start Spotify, VLC, Firefox, or MPV")
        cr.show_text(ellipsize(cr, sub, w - (tx - x) - 20))

        bc_y = y + top_h - 32
        bx_c = tx + 64
        rounded_rect(cr, bx_c - 18, bc_y - 18, 36, 36, 18)
        cr.set_source_rgba(1, 1, 1, 0.14)
        cr.fill()
        draw_media_button(cr, "prev", bx_c - 42, bc_y, 18)
        draw_media_button(cr, "pause" if med.status == "Playing" else "play", bx_c, bc_y, 20)
        draw_media_button(cr, "next", bx_c + 42, bc_y, 18)
        self._hit_regions.append(HitRegion("m_prev", bx_c - 56, bc_y - 18, 28, 36, lambda *_: self._media_action("prev")))
        self._hit_regions.append(HitRegion("m_play", bx_c - 18, bc_y - 18, 36, 36, lambda *_: self._media_action("play")))
        self._hit_regions.append(HitRegion("m_next", bx_c + 28, bc_y - 18, 28, 36, lambda *_: self._media_action("next")))

        # Audio output card
        by = y + top_h + gap
        bh = h - top_h - gap
        draw_glass_card(cr, x, by, w, bh, 16)
        self._card_title(cr, x + 14, by + 22, f"AUDIO OUTPUT · {aud.backend.upper()}", font_family)
        draw_audio_icon(cr, x + 28, by + bh * 0.62, 20, aud.volume_percent, aud.muted, aud.available)
        self._hit_regions.append(HitRegion("mute", x + 12, by + bh * 0.4, 34, 34, lambda *_: self._toggle_mute()))
        sl_x, sl_y, sl_w, sl_h = x + 54, by + bh * 0.62 - 4, w - 130, 8.0
        vol_ratio = 0.0 if (aud.muted or not aud.available) else min(1.0, aud.volume_percent / 100.0)
        draw_progress_bar(cr, sl_x, sl_y, sl_w, sl_h, vol_ratio, accent, knob=aud.available)
        self._hit_regions.append(
            HitRegion("volume_slider", sl_x - 4, sl_y - 12, sl_w + 8, sl_h + 24, lambda mx, _my, sx=sl_x, sw=sl_w: self._set_vol_from_x(mx, sx, sw))
        )
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(14)
        cr.set_source_rgba(1, 1, 1, 0.92)
        cr.move_to(x + w - 58, by + bh * 0.62 + 5)
        cr.show_text("Muted" if aud.muted else (f"{aud.volume_percent}%" if aud.available else "N/A"))
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.5)
        cr.set_source_rgba(1, 1, 1, 0.56)
        cr.move_to(x + 54, by + bh - 10)
        cr.show_text(ellipsize(cr, aud.output_device, w - 120))

    @staticmethod
    def _card_title(cr: cairo.Context, x: float, y: float, text: str, font_family: str) -> None:
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.5)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.48)
        cr.move_to(x, y)
        cr.show_text(text)

    # ---------------- Interactive Actions ----------------

    def _draw_quick_controls(self, cr, x, y, w, h, net, accent, font_family) -> None:
        """Sleek macOS Control Center pill strip: Wi-Fi, Bluetooth, Audio, Lock, Power."""
        with self._lock:
            bt_s = self._bt
            aud_s = self._audio
        gap = 8.0
        buttons = [
            ("wifi", "Wi-Fi", net.connected, self._toggle_wifi),
            ("bt", "Bluetooth", bt_s.powered, self._toggle_bluetooth),
            ("audio", "Muted" if aud_s.muted else (f"{aud_s.volume_percent}%" if aud_s.available else "Sound"), aud_s.available and not aud_s.muted, self._toggle_mute),
            ("lock", "Lock", False, lambda: self._launch_cmd(["xflock4"])),
            ("power", "Power", False, lambda: self._launch_cmd(["xfce4-session-logout"])),
        ]
        bw = (w - gap * (len(buttons) - 1)) / len(buttons)
        for i, (kind, label, active, fn) in enumerate(buttons):
            bx = x + i * (bw + gap)
            rounded_rect(cr, bx, y, bw, h, 13)
            if active:
                cr.set_source_rgba(accent[0], accent[1], accent[2], 0.62)
            elif kind == "power":
                cr.set_source_rgba(0.95, 0.28, 0.26, 0.24)
            else:
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.08)
            cr.fill_preserve()
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.22 if active else 0.12)
            cr.set_line_width(0.85)
            cr.stroke()

            icx = bx + 20.0
            icy = y + h / 2.0
            if kind == "wifi":
                draw_wifi_icon(cr, icx, icy, 15, net.connected, net.signal_percent, is_ethernet=(net.connection_type == "ethernet"))
            elif kind == "bt":
                draw_bluetooth_icon(cr, icx, icy, 14, bt_s.powered, bool(bt_s.connected_device))
            elif kind == "audio":
                draw_audio_icon(cr, icx, icy, 14, aud_s.volume_percent, aud_s.muted, aud_s.available)
            elif kind == "lock":
                draw_lock_icon(cr, icx, icy, 14)
            elif kind == "power":
                draw_power_icon(cr, icx, icy, 14)

            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.0)
            cr.set_source_rgba(1, 1, 1, 0.96 if active else 0.86)
            cr.move_to(bx + 36.0, icy + 4.0)
            cr.show_text(label)
            self._hit_regions.append(HitRegion(f"qc_{kind}", bx, y, bw, h, lambda _x, _y, f=fn: f()))

    @staticmethod
    def _launch_cmd(cmd: List[str]) -> None:
        import shutil
        if cmd and shutil.which(cmd[0]):
            try:
                subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as exc:
                logger.warning("Failed launching %s: %s", cmd, exc)

    def _toggle_wifi(self) -> None:
        def _run() -> None:
            import shutil
            if not shutil.which("nmcli"):
                return
            try:
                out = subprocess.run(["nmcli", "radio", "wifi"], stdout=subprocess.PIPE, text=True, timeout=2.0, check=False).stdout.strip().lower()
                nxt = "off" if out == "enabled" else "on"
                subprocess.run(["nmcli", "radio", "wifi", nxt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3.0, check=False)
                time.sleep(0.35)
                self._poll_once(emit_events=False)
            except Exception:
                pass
        threading.Thread(target=_run, daemon=True).start()

    def _toggle_bluetooth(self) -> None:
        def _run() -> None:
            self.bt_mon.toggle()
            time.sleep(0.35)
            self._poll_once(emit_events=False)
        threading.Thread(target=_run, daemon=True).start()

    def _toggle_mute(self) -> None:
        with self._lock:
            self._audio.muted = not self._audio.muted
            self._audio_override_until = time.monotonic() + 0.8
        self.area.queue_draw()

        def _run() -> None:
            self.audio_mon.toggle_mute()
            time.sleep(0.15)
            self._audio_override_until = 0.0
            self._poll_once(emit_events=False)

        threading.Thread(target=_run, daemon=True).start()

    def _apply_volume_async(self, pct: int) -> None:
        pct = max(0, min(100, int(pct)))
        with self._lock:
            self._audio.volume_percent = pct
            self._audio.muted = False
            self._audio.available = True
            self._last_audio_vol = pct
            self._last_audio_muted = False
            self._audio_override_until = time.monotonic() + 0.9
        self.area.queue_draw()

        with self._vol_lock:
            self._pending_vol = pct
            if self._vol_worker_active:
                return
            self._vol_worker_active = True

        def _worker() -> None:
            while True:
                with self._vol_lock:
                    target = self._pending_vol
                    self._pending_vol = None
                    if target is None:
                        self._vol_worker_active = False
                        return
                self.audio_mon.set_volume(target, unmute=True)
                time.sleep(0.03)

        threading.Thread(target=_worker, daemon=True).start()

    def _set_vol_from_x(self, mx: float, sx: float, sw: float) -> None:
        self._dragging_volume = True
        self._drag_slider_bounds = (sx, sw)
        pct = int(round(max(0.0, min(1.0, (mx - sx) / max(1.0, sw))) * 100))
        self._apply_volume_async(pct)

    def _media_action(self, action: str) -> None:
        def _run():
            if action == "play":
                self.media_mon.play_pause()
            elif action == "next":
                self.media_mon.next_track()
            elif action == "prev":
                self.media_mon.previous_track()
            time.sleep(0.15)
            self._poll_once(emit_events=False)

        threading.Thread(target=_run, daemon=True).start()
