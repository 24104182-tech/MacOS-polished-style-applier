"""GTK 3.0 floating ARGB glassmorphism Dynamic Island window."""

from __future__ import annotations

import logging
import sys
import threading
import time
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
except (ImportError, ValueError):
    Wnck = None

from core import PROJECT_ROOT
from core.config_manager import ConfigManager
from core.panel_sync import broadcast_panel_visibility
from core.process_manager import spawn_detached
from dynamic_island.actions import launch_cmd, run_media_action, toggle_wifi_radio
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
from dynamic_island.geometry import (
    SHADOW_PAD,
    HitRegion,
    apply_input_shape,
    compute_canvas_size,
    compute_pill_size,
    compute_window_position,
    sync_top_strut,
    target_monitor_geometry,
)
from dynamic_island.media_monitor import MediaInfo, MediaMonitor
from dynamic_island.network_monitor import NetworkMonitor, NetworkStats
from dynamic_island.notifications import NotificationManager
from dynamic_island.renderer import TABS, draw_collapsed, draw_expanded, draw_notification
from dynamic_island.system_monitor import SystemMonitor, SystemStats
from dynamic_island.widgets import draw_glass_surface, hex_to_rgba, rounded_rect

logger = logging.getLogger("kalios.dynamic_island.ui")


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

        self.sys_mon = SystemMonitor()
        self.net_mon = NetworkMonitor()
        self.bat_mon = BatteryMonitor()
        self.bt_mon = BluetoothMonitor()
        self.audio_mon = AudioMonitor()
        self.media_mon = MediaMonitor()
        self.notif_mgr = NotificationManager(
            default_duration_ms=int(self.config_mgr.get("dynamic_island", "notification_duration_ms", 3200))
        )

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

        self._expanded = False
        self._transition_gen = 0
        self._expand_progress = 0.0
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

        self._auto_hidden = False
        self._fullscreen_active = False
        self._sync_forced_show = False
        self._intellihide_progress = 0.0
        self._wnck_screen = None
        self._wnck_active_win = None
        self._wnck_active_handlers: List[int] = []

        self.anim = AnimationEngine(
            enabled=bool(self.config_mgr.get("dynamic_island", "animations_enabled", True)),
            speed=float(self.config_mgr.get("dynamic_island", "animation_speed", 1.0)),
            fps=60,
        )

        self._render_callbacks = {
            "settings": self._launch_settings,
            "collapse": lambda: self.set_expanded(False),
            "switch_tab": self._switch_tab,
            "mute": self._toggle_mute,
            "set_vol": self._set_vol_from_x,
            "media": self._media_action,
            "launch": launch_cmd,
            "toggle_wifi": self._toggle_wifi,
            "toggle_bt": self._toggle_bluetooth,
        }

        self._setup_window()
        self._connect_signals()
        self._setup_intellihide()

        self._sys = self.sys_mon.read()
        self._clock_id = GLib.timeout_add(1000, self._on_clock_tick)
        self._eq_id: Optional[int] = None
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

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

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
            self._has_rgba = True
        elif visual is not None:
            self.set_visual(visual)
            self._has_rgba = False

        css = Gtk.CssProvider()
        css.load_from_data(b"window, #kalios-island-area { background-color: transparent; background: none; }")
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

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
            except (TypeError, AttributeError) as exc:
                logger.debug("Display monitor signals unavailable: %s", exc)
        screen = self.get_screen()
        if screen is not None:
            try:
                screen.connect("size-changed", lambda *_: GLib.idle_add(self._reposition_top_center))
                screen.connect("composited-changed", self._on_composited_changed)
            except (TypeError, AttributeError) as exc:
                logger.debug("Screen signals unavailable: %s", exc)

    def _on_composited_changed(self, screen: Gdk.Screen) -> None:
        self._has_rgba = bool(screen.is_composited())
        self.queue_draw()

    def _target_monitor_geometry(self) -> Tuple[int, int, int, int]:
        return target_monitor_geometry(self.config_mgr)

    def _current_pill_size(self) -> Tuple[float, float, float]:
        return compute_pill_size(
            self.config_mgr,
            self._expanded,
            self._expand_progress,
            self.notif_mgr.current() is not None,
        )

    def _window_canvas_size(self) -> Tuple[int, int]:
        return compute_canvas_size(
            self.config_mgr,
            self._expanded,
            self.anim.is_active("expand"),
            self.notif_mgr.current() is not None,
        )

    def _update_window_geometry(self) -> None:
        win_w, win_h = self._window_canvas_size()
        self.set_size_request(win_w, win_h)
        self.resize(win_w, win_h)
        self._reposition_top_center(win_w)
        GLib.idle_add(self._sync_input_shape_current)

    def _reposition_top_center(self, win_w: Optional[int] = None) -> bool:
        if win_w is None:
            win_w, _ = self._window_canvas_size()
        x, y = compute_window_position(self.config_mgr, win_w)
        self.move(x, y)
        self.set_keep_above(True)
        self._sync_top_strut(x, y, win_w)
        return False

    def _sync_input_shape(self, px: float, py: float, pw: float, ph: float) -> None:
        self._last_input_rect = apply_input_shape(
            self.get_window(), self._last_input_rect, px, py, pw, ph
        )

    def _sync_input_shape_current(self) -> bool:
        px, py, pw, ph, _ = self._pill_rect()
        self._sync_input_shape(px, py, pw, ph)
        return False

    def _sync_top_strut(self, win_x: int, win_y: int, win_w: int) -> None:
        self._last_strut_top = sync_top_strut(
            self.get_window(), self.config_mgr, win_x, win_y, win_w, self._expanded, self._last_strut_top
        )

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
        except (AttributeError, TypeError, GLib.Error) as exc:
            logger.debug("Wnck intellihide unavailable: %s", exc)

    def _on_wnck_active_changed(self, screen, _prev) -> None:
        if self._wnck_active_win is not None:
            for hid in self._wnck_active_handlers:
                try:
                    self._wnck_active_win.disconnect(hid)
                except (TypeError, AttributeError):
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
            except (TypeError, AttributeError) as exc:
                logger.debug("Wnck active-window signal bind failed: %s", exc)
        self._evaluate_intellihide()

    def sync_show(self) -> None:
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
                            px0, px1 = ix + SHADOW_PAD, ix + iw - SHADOW_PAD
                            py0, py1 = iy + 10, iy + 54
                            if wx < px1 and (wx + ww) > px0 and wy < py1 and (wy + wh) > py0:
                                should_tuck = True
                        except (AttributeError, TypeError, ValueError) as exc:
                            logger.debug("Window geometry check failed: %s", exc)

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
        self._last_strut_top = -1
        self._update_window_geometry()
        self._evaluate_intellihide()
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
            if not self._dragging_volume and time.monotonic() >= self._audio_override_until:
                self._audio = aud_s
            self._media = med_s

        if emit_events and self.config_mgr.get("dynamic_island", "notifications_enabled", True):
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

            if self._last_net_conn is not None and net_s.connected != self._last_net_conn:
                if net_s.connected:
                    label = net_s.ssid or net_s.interface or "Connected"
                    GLib.idle_add(self.push_notification, "Network Connected", label, "network", 2800, None)
                else:
                    GLib.idle_add(self.push_notification, "Network Offline", "No active connection", "warning", 2800, None)
            self._last_net_conn = net_s.connected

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

        GLib.idle_add(self._sync_eq_timer, med_s.available and med_s.status == "Playing")
        if not self._auto_hidden or self._expanded:
            GLib.idle_add(self.area.queue_draw)

    def _poll_loop(self) -> None:
        first = True
        while self._poll_running:
            if not first:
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
                    sys_s = self.sys_mon.read()
                    with self._lock:
                        self._sys = sys_s
                    if not self._auto_hidden:
                        GLib.idle_add(self.area.queue_draw)
            except Exception as exc:
                logger.warning("Poll cycle error: %s", exc)
            first = False

    def _on_clock_tick(self) -> bool:
        if not self._expanded and self.notif_mgr.current() is None:
            w, _ = self._window_canvas_size()
            if abs(self.get_size()[0] - w) > 8:
                self._update_window_geometry()
        if self._auto_hidden and not self._expanded:
            return True
        now = datetime.now()
        show_sec = bool(self.config_mgr.get("dynamic_island", "show_seconds", False))
        cur_str = now.strftime("%H:%M:%S" if show_sec else "%H:%M")
        if cur_str != self._last_clock_str:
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
        self.anim.animate("hover", self._hover_boost, 1.0, 0.18, self._set_hover, easing=ease_out_cubic)
        broadcast_panel_visibility(True, source="dynamic_island")
        return False

    def _on_leave(self, _w, _ev) -> bool:
        self._hovered = False
        self.anim.animate("hover", self._hover_boost, 0.0, 0.22, self._set_hover, easing=ease_out_cubic)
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
            if not self.config_mgr.get("dynamic_island", "locked", False):
                self._dragging_window = True
                self._drag_moved = True
                self._drag_start_root = (ev.x_root, ev.y_root)
                self._drag_start_win = self.get_position()
                return True
            return False
        if ev.button != 1:
            return False

        if (ev.state & Gdk.ModifierType.MOD1_MASK) and not self.config_mgr.get("dynamic_island", "locked", False):
            self._dragging_window = True
            self._drag_moved = True
            self._drag_start_root = (ev.x_root, ev.y_root)
            self._drag_start_win = self.get_position()
            return True

        for hr in reversed(self._hit_regions):
            if hr.contains(ev.x, ev.y):
                hr.action(ev.x, ev.y)
                return True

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
        spawn_detached([sys.executable, "-m", "settings_app.main"], cwd=str(PROJECT_ROOT))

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

    # ---------------- Drawing ----------------

    def _pill_rect(self) -> Tuple[float, float, float, float, float]:
        alloc = self.area.get_allocation()
        pw, ph, pr = self._current_pill_size()
        px = (alloc.width - pw) / 2.0
        py = 12.0
        return px, py, pw, ph, pr

    def _on_draw(self, _widget, cr: cairo.Context) -> bool:
        self._hit_regions.clear()
        alloc = self.area.get_allocation()

        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.0)
        cr.rectangle(0, 0, alloc.width, alloc.height)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)

        px, py, pw, ph, pr = self._pill_rect()
        if self._intellihide_progress > 0.02 and not self._expanded:
            tuck = self._intellihide_progress
            if tuck >= 0.92:
                hx_w = 148.0
                hx = (alloc.width - hx_w) / 2.0
                self._sync_input_shape(0.0, 0.0, float(alloc.width), 10.0)
                rounded_rect(cr, hx, 0.0, hx_w, 5.0, 3.0)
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
        accent = hex_to_rgba(str(cfg.get("appearance", "accent_color", "#5B9BFF")), 1.0)
        rim_hex = str(cfg.get("appearance", "rim_color", "#DCE8FF"))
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

        cr.save()
        rounded_rect(cr, px + 1, py + 1, pw - 2, ph - 2, max(2.0, pr - 1))
        cr.clip()

        with self._lock:
            sys_s = self._sys
            net_s = self._net
            bat_s = self._bat
            bt_s = self._bt
            aud_s = self._audio
            med_s = self._media

        if self._expand_progress < 0.28:
            notif = self.notif_mgr.current()
            if notif is not None:
                draw_notification(cr, px, py, pw, ph, notif, self.notif_mgr.remaining_ratio(), accent, font_family)
            else:
                draw_collapsed(
                    cr, px, py, pw, ph, cfg, net_s, bat_s, bt_s, aud_s, med_s,
                    self._eq_phase, accent, font_family, self._hit_regions, self._toggle_mute,
                )
        else:
            cr.push_group()
            draw_expanded(
                cr, px, py, pw, ph, cfg, self._active_tab,
                sys_s, net_s, bat_s, bt_s, aud_s, med_s,
                self._eq_phase, accent, font_family, self._hit_regions, self._render_callbacks,
            )
            cr.pop_group_to_source()
            cr.paint_with_alpha(max(0.0, min(1.0, self._content_alpha)))

        cr.restore()
        return True

    def _switch_tab(self, tab: str) -> None:
        with self._lock:
            if tab in TABS:
                self._active_tab = tab
        self._content_alpha = 1.0
        self._reset_auto_collapse()
        self.area.queue_draw()

    # ---------------- Actions ----------------

    def _toggle_wifi(self) -> None:
        threading.Thread(
            target=toggle_wifi_radio,
            args=(lambda: self._poll_once(emit_events=False),),
            daemon=True,
        ).start()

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
        threading.Thread(
            target=run_media_action,
            args=(self.media_mon, action, lambda: self._poll_once(emit_events=False)),
            daemon=True,
        ).start()
