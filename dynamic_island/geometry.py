"""Geometry, monitor placement, input-shape mask, and X11 strut helpers for Dynamic Island."""

from __future__ import annotations

import logging
import math
import shutil
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

import cairo
import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

from core.config_manager import ConfigManager
from core.process_manager import spawn_detached

logger = logging.getLogger("kalios.dynamic_island.geometry")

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


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def target_monitor_geometry(config_mgr: ConfigManager) -> Tuple[int, int, int, int]:
    display = Gdk.Display.get_default()
    if display is None:
        return 0, 0, 1920, 1080
    idx = int(config_mgr.get("dynamic_island", "monitor_index", -1))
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


def compute_pill_size(
    config_mgr: ConfigManager,
    expanded: bool,
    expand_progress: float,
    has_active_notif: bool,
) -> Tuple[float, float, float]:
    cw = float(config_mgr.get("dynamic_island", "width", 420))
    ch = float(config_mgr.get("dynamic_island", "height", 48))
    cr = float(config_mgr.get("dynamic_island", "corner_radius", 24))
    ew = float(config_mgr.get("dynamic_island", "expanded_width", 620))
    eh = float(config_mgr.get("dynamic_island", "expanded_height", 340))
    er = float(config_mgr.get("dynamic_island", "expanded_corner_radius", 28))

    _, _, mw, mh = target_monitor_geometry(config_mgr)
    ew = min(ew, max(380.0, mw - 40.0))
    eh = min(eh, max(200.0, mh - 80.0))

    if not expanded and expand_progress < 0.05 and has_active_notif:
        cw = max(cw, 456.0)
        ch = max(ch, 58.0)

    w = lerp(cw, ew, expand_progress)
    h = lerp(ch, eh, expand_progress)
    r = lerp(cr, er, expand_progress)
    return max(180.0, w), max(30.0, h), max(4.0, r)


def compute_canvas_size(
    config_mgr: ConfigManager,
    expanded: bool,
    animating_expand: bool,
    has_active_notif: bool,
) -> Tuple[int, int]:
    cw = float(config_mgr.get("dynamic_island", "width", 420))
    ch = float(config_mgr.get("dynamic_island", "height", 48))
    ew = float(config_mgr.get("dynamic_island", "expanded_width", 620))
    eh = float(config_mgr.get("dynamic_island", "expanded_height", 340))
    _, _, mw, mh = target_monitor_geometry(config_mgr)
    ew = min(ew, max(380.0, mw - 40.0))
    eh = min(eh, max(200.0, mh - 80.0))
    if expanded or animating_expand:
        max_w, max_h = max(cw, ew) + 32.0, max(ch, eh) + 24.0
    else:
        notif_bump_w = 40.0 if has_active_notif else 0.0
        notif_bump_h = 14.0 if has_active_notif else 0.0
        max_w = cw + notif_bump_w
        max_h = ch + notif_bump_h
    return int(math.ceil(max_w + SHADOW_PAD * 2)), int(math.ceil(max_h + SHADOW_PAD * 2))


def compute_window_position(
    config_mgr: ConfigManager,
    win_w: int,
) -> Tuple[int, int]:
    mx, my, mw, mh = target_monitor_geometry(config_mgr)
    top_margin = int(config_mgr.get("dynamic_island", "top_margin", 6))
    saved_x = int(config_mgr.get("dynamic_island", "pos_x", -1))
    saved_y = int(config_mgr.get("dynamic_island", "pos_y", -1))
    if saved_x >= 0 and saved_y >= 0:
        x = max(mx - SHADOW_PAD, min(mx + mw - win_w + SHADOW_PAD, saved_x))
        y = max(my - 12, min(my + mh - 60, saved_y))
    else:
        x = mx + int((mw - win_w) / 2)
        y = my + max(0, top_margin - 12)
    return x, y


def apply_input_shape(
    gdk_win: Optional[Gdk.Window],
    last_rect: Optional[Tuple[int, int, int, int]],
    px: float,
    py: float,
    pw: float,
    ph: float,
) -> Optional[Tuple[int, int, int, int]]:
    """Mask X11 input strictly to the visible pill so transparent shadow passes clicks through."""
    if gdk_win is None:
        return last_rect
    rect = (int(round(px)), int(round(py)), max(1, int(round(pw))), max(1, int(round(ph))))
    if rect == last_rect:
        return last_rect
    try:
        region = cairo.Region(cairo.RectangleInt(*rect))
        gdk_win.input_shape_combine_region(region, 0, 0)
    except (AttributeError, TypeError, cairo.Error) as exc:
        logger.debug("input_shape_combine_region failed: %s", exc)
    return rect


def sync_top_strut(
    gdk_win: Optional[Gdk.Window],
    config_mgr: ConfigManager,
    win_x: int,
    win_y: int,
    win_w: int,
    expanded: bool,
    last_strut_top: int,
) -> int:
    """Reserve top strut ONLY when docked near top edge so maximized windows never hide behind pill."""
    if gdk_win is None:
        return last_strut_top
    reserve = bool(config_mgr.get("dynamic_island", "reserve_strut", True))
    _, my, _, _ = target_monitor_geometry(config_mgr)
    top_margin = int(config_mgr.get("dynamic_island", "top_margin", 6))
    ch = int(config_mgr.get("dynamic_island", "height", 44))
    near_top = (win_y - my) <= (top_margin + 24)
    top_strut = (
        (max(0, win_y - my) + 12 + ch + 4)
        if (reserve and near_top and not expanded)
        else (last_strut_top if (expanded and last_strut_top > 0) else 0)
    )
    if top_strut == last_strut_top:
        return last_strut_top
    try:
        if not shutil.which("xprop") or not hasattr(gdk_win, "get_xid"):
            return top_strut
        xid = hex(int(gdk_win.get_xid()))
        start_x = max(0, win_x + SHADOW_PAD)
        end_x = max(start_x, win_x + win_w - SHADOW_PAD)
        if top_strut > 0:
            partial_s = f"0, 0, {top_strut}, 0, 0, 0, 0, 0, {start_x}, {end_x}, 0, 0"
            basic_s = f"0, 0, {top_strut}, 0"
            spawn_detached(["xprop", "-id", xid, "-f", "_NET_WM_STRUT_PARTIAL", "32c", "-set", "_NET_WM_STRUT_PARTIAL", partial_s])
            spawn_detached(["xprop", "-id", xid, "-f", "_NET_WM_STRUT", "32c", "-set", "_NET_WM_STRUT", basic_s])
        else:
            spawn_detached(["xprop", "-id", xid, "-remove", "_NET_WM_STRUT_PARTIAL"])
            spawn_detached(["xprop", "-id", xid, "-remove", "_NET_WM_STRUT"])
    except (OSError, ValueError, AttributeError) as exc:
        logger.debug("Failed updating _NET_WM_STRUT_PARTIAL: %s", exc)
    return top_strut
