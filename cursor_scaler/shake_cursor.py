"""CachyOS / macOS-style dynamic cursor enlarger triggered by continuous movement.

Engineered to NEVER get stuck mid-screen:
- Throttled 33Hz sampling avoids flooding Picom/XFWM4 with ConfigureNotify events.
- Noise filter ignores tiny touchpad jitter (< 3px).
- Guaranteed hard-hide safety timeout clears the overlay unconditionally after 0.5s idle.
- 100% click-through empty X11 input region so mouse clicks never break.
"""

from __future__ import annotations

import logging
import math
import os
import signal
import time
from collections import deque
from typing import Deque, Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from core.config_manager import ConfigManager
from core.logging_config import configure_logging
from core.process_manager import is_running, remove_pid, write_pid

logger = logging.getLogger("kalios.cursor_scaler")

POINTER_PATH: Tuple[Tuple[float, float], ...] = (
    (0.0, 0.0),
    (0.0, 21.0),
    (5.4, 16.0),
    (8.9, 23.0),
    (12.2, 21.4),
    (8.8, 14.5),
    (15.2, 14.5),
)


class ShakeCursorOverlay(Gtk.Window):
    """Click-through ARGB overlay displaying an enlarged pointer during continuous motion."""

    CANVAS_SIZE = 152
    HOTSPOT_PAD = 18

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(type=Gtk.WindowType.POPUP)
        self.cfg = config_mgr
        self._display = Gdk.Display.get_default()
        self._seat = self._display.get_default_seat() if self._display else None
        self._pointer = self._seat.get_pointer() if self._seat else None

        self._scale = 1.0
        self._target_scale = 1.0
        self._visible_overlay = False
        self._last_pos: Optional[Tuple[int, int]] = None
        self._last_drawn_pos: Optional[Tuple[int, int]] = None
        self._last_drawn_scale: float = 1.0
        self._motion_samples: Deque[Tuple[float, float]] = deque(maxlen=40)
        self._last_move_ts = 0.0
        self._timer_id: Optional[int] = None

        self._setup_window()
        # 30ms (~33Hz) stays buttery smooth while never stalling Picom/XFWM4.
        self._timer_id = GLib.timeout_add(30, self._tick)

    def _setup_window(self) -> None:
        self.set_title("KaliOS Cursor Overlay")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_app_paintable(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.stick()
        self.set_accept_focus(False)
        self.set_size_request(self.CANVAS_SIZE, self.CANVAS_SIZE)
        self.resize(self.CANVAS_SIZE, self.CANVAS_SIZE)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)

        css = Gtk.CssProvider()
        css.load_from_data(b"window, #kalios-cursor-area { background-color: transparent; background: none; }")
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.area = Gtk.DrawingArea()
        self.area.set_name("kalios-cursor-area")
        self.area.connect("draw", self._on_draw)
        self.add(self.area)
        self.connect("realize", self._apply_clickthrough)
        self.connect("destroy", self._on_destroy)

    def _apply_clickthrough(self, *_args) -> None:
        gdk_win = self.get_window()
        if gdk_win is None:
            return
        try:
            # Gtk.WindowType.POPUP already sets override_redirect=True in GTK 3.
            gdk_win.input_shape_combine_region(cairo.Region(), 0, 0)
        except (AttributeError, TypeError, cairo.Error) as exc:
            logger.debug("clickthrough setup failed: %s", exc)

    def _on_destroy(self, *_args) -> None:
        if self._timer_id is not None:
            GLib.source_remove(self._timer_id)
            self._timer_id = None

    def _read_pointer(self) -> Optional[Tuple[int, int]]:
        if self._pointer is None:
            return None
        try:
            _screen, x, y = self._pointer.get_position()
            return int(x), int(y)
        except (AttributeError, TypeError, ValueError):
            return None

    def _force_hide(self) -> None:
        self._scale = 1.0
        self._target_scale = 1.0
        self._last_drawn_pos = None
        self._last_drawn_scale = 1.0
        self._motion_samples.clear()
        if self._visible_overlay:
            self._visible_overlay = False
            self.move(-500, -500)
            self.hide()
            if self._display:
                try:
                    self._display.flush()
                except (AttributeError, RuntimeError):
                    pass

    def _tick(self) -> bool:
        if not bool(self.cfg.get("cursor", "dynamic_scale_enabled", True)):
            self._force_hide()
            return True

        pos = self._read_pointer()
        if pos is None:
            self._force_hide()
            return True

        now = time.monotonic()
        if self._last_pos is not None:
            dx = pos[0] - self._last_pos[0]
            dy = pos[1] - self._last_pos[1]
            dist = math.hypot(dx, dy)
            # Filter tiny jitter so resting cursor always decays cleanly.
            if dist >= 3.0:
                self._motion_samples.append((now, dist))
                self._last_move_ts = now
        self._last_pos = pos

        # Rolling 0.38s motion window.
        cutoff = now - 0.38
        while self._motion_samples and self._motion_samples[0][0] < cutoff:
            self._motion_samples.popleft()

        idle_s = now - self._last_move_ts if self._last_move_ts > 0 else 999.0

        # Hard safety guarantee: ALWAYS hide once stopped for >= 0.45s.
        if idle_s >= 0.45:
            self._force_hide()
            return True

        total_dist = sum(d for _, d in self._motion_samples)
        threshold = float(self.cfg.get("cursor", "motion_threshold_px", 320))
        max_scale = min(3.4, max(1.4, float(self.cfg.get("cursor", "max_scale", 2.6))))

        if idle_s > 0.16:
            self._target_scale = 1.0
        elif total_dist >= threshold:
            ratio = min(1.0, (total_dist - threshold) / 850.0)
            self._target_scale = 1.25 + (max_scale - 1.25) * (ratio ** 0.72)
        else:
            self._target_scale = 1.0

        if self._target_scale > self._scale:
            self._scale += (self._target_scale - self._scale) * 0.36
        else:
            # Fast decisive shrink so cursor never lingers mid-screen.
            self._scale += (self._target_scale - self._scale) * 0.42
            if self._scale < 1.12:
                self._force_hide()
                return True

        if self._scale > 1.08:
            target_win_pos = (pos[0] - self.HOTSPOT_PAD, pos[1] - self.HOTSPOT_PAD)
            gdk_win = self.get_window()
            if not self._visible_overlay:
                self.move(*target_win_pos)
                self._visible_overlay = True
                self.show_all()
                self._apply_clickthrough()
                self.area.queue_draw()
            else:
                if target_win_pos != self._last_drawn_pos:
                    if gdk_win is not None:
                        gdk_win.move(*target_win_pos)
                    else:
                        self.move(*target_win_pos)
                if abs(self._scale - self._last_drawn_scale) > 0.025:
                    self.area.queue_draw()
            self._last_drawn_pos = target_win_pos
            self._last_drawn_scale = self._scale
        else:
            self._force_hide()
        return True

    def _on_draw(self, _widget, cr: cairo.Context) -> bool:
        alloc = self.area.get_allocation()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.rectangle(0, 0, alloc.width, alloc.height)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)

        if self._scale <= 1.05:
            return True

        cr.save()
        cr.translate(self.HOTSPOT_PAD, self.HOTSPOT_PAD)
        cr.scale(self._scale, self._scale)

        for ox, oy, lw, a in ((1.0, 1.8, 3.2, 0.22), (0.5, 1.1, 2.0, 0.28)):
            cr.save()
            cr.translate(ox, oy)
            self._trace_pointer(cr)
            cr.set_source_rgba(0.0, 0.0, 0.0, a)
            cr.fill_preserve()
            cr.set_line_width(lw)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.stroke()
            cr.restore()

        self._trace_pointer(cr)
        cr.set_source_rgba(0.04, 0.05, 0.08, 0.98)
        cr.fill_preserve()
        cr.set_source_rgba(0.98, 0.99, 1.0, 0.98)
        cr.set_line_width(1.6)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
        cr.restore()
        return True

    @staticmethod
    def _trace_pointer(cr: cairo.Context) -> None:
        cr.new_path()
        cr.move_to(*POINTER_PATH[0])
        for pt in POINTER_PATH[1:]:
            cr.line_to(*pt)
        cr.close_path()


def main() -> int:
    cfg = ConfigManager()
    configure_logging("cursor_scaler", cfg.get("system", "log_level", "INFO"))
    if not os.environ.get("DISPLAY"):
        logger.error("No DISPLAY set.")
        return 1
    if is_running("cursor_scaler", exclude_self=True):
        return 0
    write_pid("cursor_scaler")
    win = ShakeCursorOverlay(cfg)
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(Gtk.main_quit))
    try:
        Gtk.main()
    finally:
        remove_pid("cursor_scaler")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
