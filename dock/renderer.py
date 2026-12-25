"""Cairo rendering helpers for the Liquid Glass floating dock."""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Tuple

import cairo
import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

from dock.apps import DockItem
from dynamic_island.animations import lerp
from dynamic_island.widgets import draw_liquid_glass_pill, rounded_rect


def render_dock(
    cr: cairo.Context,
    alloc_w: int,
    alloc_h: int,
    items: List[DockItem],
    dock_w: float,
    dock_h: float,
    base_icon: float,
    icon_gap: float,
    divider_w: float,
    pad_x: float,
    bottom_gap: int,
    shadow_pad_top: float,
    shadow_pad_bot: float,
    hide_progress: float,
    hovered_idx: int,
    has_rgba: bool,
    tint: str,
    rim: str,
    font_family: str,
    sync_input_shape: Callable[[float, float, float, float], None],
    item_rects_out: List[Tuple[float, float, float, float, int]],
) -> None:
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.rectangle(0, 0, alloc_w, alloc_h)
    cr.fill()
    cr.set_operator(cairo.OPERATOR_OVER)

    item_rects_out.clear()
    dock_x = (alloc_w - dock_w) / 2.0
    dock_y = shadow_pad_top

    bottom_off = max(0.0, float(shadow_pad_bot - bottom_gap))
    screen_bot_local = alloc_h - bottom_off
    if hide_progress >= 0.92:
        bar_w = 180.0
        bx = (alloc_w - bar_w) / 2.0
        by = screen_bot_local - 6.0
        sync_input_shape(max(0.0, dock_x - 16.0), max(0.0, screen_bot_local - 10.0), dock_w + 32.0, 12.0)
        rounded_rect(cr, bx, by, bar_w, 4.5, 2.5)
        cr.set_source_rgba(0.88, 0.94, 1.0, 0.56)
        cr.fill()
        return

    slide_y = lerp(0.0, dock_h + bottom_gap + 8.0, hide_progress)
    dy = dock_y + slide_y
    sync_input_shape(dock_x - 8, max(0.0, dy - 26), dock_w + 16, dock_h + 34)

    draw_liquid_glass_pill(
        cr,
        dock_x,
        dy,
        dock_w,
        dock_h,
        radius=22.0,
        tint_hex=tint,
        opacity=0.40 if has_rgba else 0.88,
        rim_opacity=0.48,
        shadow_enabled=True,
        rim_hex=rim,
    )

    cur_x = dock_x + pad_x
    base_y_bottom = dy + dock_h - 9.0
    hovered_tooltip: Optional[Tuple[str, float, float]] = None

    for idx, it in enumerate(items):
        if it.is_divider_before:
            lx = cur_x + divider_w / 2.0 - 3.0
            cr.set_source_rgba(0.85, 0.92, 1.0, 0.30)
            cr.set_line_width(1.0)
            cr.move_to(lx, dy + 14.0)
            cr.line_to(lx, dy + dock_h - 14.0)
            cr.stroke()
            cur_x += divider_w

        sz = base_icon * it.scale
        cx = cur_x + base_icon / 2.0
        ix = cx - sz / 2.0
        iy = base_y_bottom - sz + it.bounce_offset
        item_rects_out.append((cur_x, dy + 6.0, base_icon, base_icon, idx))

        if it.pixbuf_cache is not None:
            pw, ph = it.pixbuf_cache.get_width(), it.pixbuf_cache.get_height()
            cr.save()
            cr.translate(ix, iy)
            cr.scale(sz / float(pw), sz / float(ph))
            Gdk.cairo_set_source_pixbuf(cr, it.pixbuf_cache, 0, 0)
            cr.paint()
            cr.restore()
        else:
            rounded_rect(cr, ix, iy, sz, sz, sz * 0.24)
            cr.set_source_rgba(0.36, 0.60, 1.0, 0.85)
            cr.fill()

        if it.running:
            dot_y = dy + dock_h - 4.2
            cr.new_sub_path()
            cr.arc(cx, dot_y, 2.3 if it.active else 1.8, 0, 2 * math.pi)
            cr.set_source_rgba(0.92, 0.96, 1.0, 0.98 if it.active else 0.62)
            cr.fill()

        if idx == hovered_idx and hide_progress < 0.15:
            hovered_tooltip = (it.name, cx, iy - 10.0)

        cur_x += base_icon + (icon_gap if idx < len(items) - 1 else 0.0)

    if hovered_tooltip:
        label, tcx, tby = hovered_tooltip
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.0)
        ext = cr.text_extents(label)
        tw = ext.width + 20.0
        th = 24.0
        tx = max(6.0, min(alloc_w - tw - 6.0, tcx - tw / 2.0))
        ty = max(2.0, tby - th)
        draw_liquid_glass_pill(cr, tx, ty, tw, th, 9.0, tint_hex="#0C173B", opacity=0.72, rim_opacity=0.42, shadow_enabled=False)
        cr.set_source_rgba(0.96, 0.98, 1.0, 0.98)
        cr.move_to(tx + 10.0, ty + 16.0)
        cr.show_text(label)
