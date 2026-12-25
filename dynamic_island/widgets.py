"""High-precision Cairo vector widgets and icons for the Dynamic Island UI."""

from __future__ import annotations

import math
from typing import List, Tuple

import cairo


def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    h = (hex_color or "#0A84FF").lstrip("#")
    if len(h) != 6:
        h = "0A84FF"
    try:
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
    except ValueError:
        r, g, b = 0.04, 0.52, 1.0
    return r, g, b, max(0.0, min(1.0, alpha))


def rounded_rect(cr: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    """Append a smooth rounded rectangle / pill path."""
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def draw_glass_surface(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    radius: float,
    tint_hex: str = "#0B0D12",
    opacity: float = 0.90,
    border_opacity: float = 0.16,
    shadow_enabled: bool = True,
    hover_boost: float = 0.0,
    rim_hex: str = "#DCEBFF",
) -> None:
    """Draw a macOS Sonoma black glassmorphism pill with specular rim and soft shadow."""
    r, g, b, _ = hex_to_rgba(tint_hex, 1.0)

    # Soft multi-layer ambient shadow (drawn in transparent margin around pill).
    if shadow_enabled:
        for step, alpha_scale, offset_y in ((14, 0.06, 6), (8, 0.10, 4), (3, 0.16, 2)):
            rounded_rect(cr, x - step * 0.45, y + offset_y, w + step * 0.9, h + step * 0.35, radius + step * 0.35)
            cr.set_source_rgba(0.0, 0.0, 0.0, alpha_scale)
            cr.fill()

    # Main translucent glass fill with subtle vertical sheen.
    rounded_rect(cr, x, y, w, h, radius)
    grad = cairo.LinearGradient(x, y, x, y + h)
    top_boost = min(0.08, hover_boost * 0.05)
    grad.add_color_stop_rgba(0.0, min(1.0, r + 0.06 + top_boost), min(1.0, g + 0.06 + top_boost), min(1.0, b + 0.08 + top_boost), opacity)
    grad.add_color_stop_rgba(0.45, r + top_boost * 0.4, g + top_boost * 0.4, b + top_boost * 0.4, min(0.98, opacity + 0.03))
    grad.add_color_stop_rgba(1.0, max(0.0, r - 0.03), max(0.0, g - 0.03), max(0.0, b - 0.03), min(0.98, opacity + 0.05))
    cr.set_source(grad)
    cr.fill_preserve()

    # Subtle radial top specular glow.
    cr.save()
    cr.clip()
    glow = cairo.RadialGradient(x + w * 0.5, y - h * 0.2, 4, x + w * 0.5, y + h * 0.1, max(w * 0.55, 60))
    glow.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.09 + hover_boost * 0.05)
    glow.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
    cr.set_source(glow)
    cr.paint()
    cr.restore()

    # Crisp glass hairline border (harmonized specular rim from wallpaper palette).
    rr, rg, rb, _ = hex_to_rgba(rim_hex, 1.0)
    rounded_rect(cr, x + 0.5, y + 0.5, w - 1.0, h - 1.0, max(0.0, radius - 0.5))
    bgrad = cairo.LinearGradient(x, y, x, y + h)
    bgrad.add_color_stop_rgba(0.0, rr, rg, rb, min(0.68, border_opacity * 1.55 + hover_boost * 0.10))
    bgrad.add_color_stop_rgba(0.45, rr * 0.88, rg * 0.88, rb * 0.88, min(0.42, border_opacity * 0.95))
    bgrad.add_color_stop_rgba(1.0, rr * 0.78, rg * 0.78, rb * 0.78, min(0.32, border_opacity * 0.62))
    cr.set_source(bgrad)
    cr.set_line_width(1.1)
    cr.stroke()


def draw_liquid_glass_pill(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    radius: float,
    tint_hex: str = "#162A64",
    opacity: float = 0.38,
    rim_opacity: float = 0.44,
    shadow_enabled: bool = True,
    rim_hex: str = "#DCEBFF",
) -> None:
    """Draw a crystal-clear macOS Liquid Glass cobalt-tinted pill matching the silk wallpaper."""
    r, g, b, _ = hex_to_rgba(tint_hex, 1.0)
    if shadow_enabled:
        for step, a, oy in ((14, 0.08, 6), (7, 0.12, 4), (3, 0.18, 2)):
            rounded_rect(cr, x - step * 0.35, y + oy, w + step * 0.7, h + step * 0.28, radius + step * 0.3)
            cr.set_source_rgba(0.01, 0.03, 0.12, a)
            cr.fill()

    rounded_rect(cr, x, y, w, h, radius)
    grad = cairo.LinearGradient(x, y, x, y + h)
    grad.add_color_stop_rgba(0.0, min(1.0, r + 0.22), min(1.0, g + 0.24), min(1.0, b + 0.28), max(0.18, opacity * 0.95))
    grad.add_color_stop_rgba(0.5, r + 0.05, g + 0.06, b + 0.10, opacity)
    grad.add_color_stop_rgba(1.0, max(0.0, r - 0.04), max(0.0, g - 0.03), max(0.0, b - 0.01), min(0.85, opacity + 0.08))
    cr.set_source(grad)
    cr.fill_preserve()

    # Soft caustic top sheen inside glass
    cr.save()
    cr.clip()
    sheen = cairo.LinearGradient(x, y, x, y + h * 0.45)
    sheen.add_color_stop_rgba(0.0, 0.92, 0.96, 1.0, 0.20)
    sheen.add_color_stop_rgba(1.0, 0.85, 0.92, 1.0, 0.0)
    cr.set_source(sheen)
    cr.rectangle(x, y, w, h * 0.45)
    cr.fill()
    cr.restore()

    # Bright thin specular Liquid Glass rim harmonized with wallpaper
    rr, rg, rb, _ = hex_to_rgba(rim_hex, 1.0)
    rounded_rect(cr, x + 0.55, y + 0.55, w - 1.1, h - 1.1, max(0.0, radius - 0.55))
    rgrad = cairo.LinearGradient(x, y, x, y + h)
    rgrad.add_color_stop_rgba(0.0, min(1.0, rr * 1.03), min(1.0, rg * 1.03), min(1.0, rb * 1.03), min(0.75, rim_opacity * 1.25))
    rgrad.add_color_stop_rgba(0.5, rr * 0.85, rg * 0.85, rb * 0.85, rim_opacity * 0.65)
    rgrad.add_color_stop_rgba(1.0, rr * 0.92, rg * 0.92, rb * 0.92, rim_opacity * 0.85)
    cr.set_source(rgrad)
    cr.set_line_width(1.15)
    cr.stroke()


def draw_glass_card(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    radius: float = 14.0,
    highlight: bool = False,
) -> None:
    """Draw a subtle inner frosted card inside the expanded Dynamic Island."""
    rounded_rect(cr, x, y, w, h, radius)
    alpha = 0.085 if highlight else 0.055
    cr.set_source_rgba(1.0, 1.0, 1.0, alpha)
    cr.fill_preserve()
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.13 if highlight else 0.08)
    cr.set_line_width(0.85)
    cr.stroke()


def draw_wifi_icon(
    cr: cairo.Context,
    cx: float,
    cy: float,
    size: float,
    connected: bool,
    signal_pct: int | None = None,
    color: Tuple[float, float, float, float] = (1, 1, 1, 0.92),
    is_ethernet: bool = False,
) -> None:
    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    if is_ethernet and connected:
        cr.set_source_rgba(*color)
        cr.set_line_width(1.4)
        rounded_rect(cr, cx - size * 0.45, cy - size * 0.32, size * 0.9, size * 0.64, 2.0)
        cr.stroke()
        cr.move_to(cx - size * 0.18, cy + size * 0.32)
        cr.line_to(cx - size * 0.18, cy + size * 0.48)
        cr.move_to(cx + size * 0.18, cy + size * 0.32)
        cr.line_to(cx + size * 0.18, cy + size * 0.48)
        cr.stroke()
        cr.restore()
        return

    base_y = cy + size * 0.32
    level = 3 if (signal_pct is None and connected) else (
        0 if not connected else (1 if signal_pct < 35 else (2 if signal_pct < 70 else 3))
    )
    cr.set_line_width(max(1.3, size * 0.115))
    for i, rad_f in enumerate((0.26, 0.49, 0.72), start=1):
        cr.new_sub_path()
        cr.arc(cx, base_y, size * rad_f, -math.pi * 0.78, -math.pi * 0.22)
        if connected and i <= level:
            cr.set_source_rgba(*color)
        else:
            cr.set_source_rgba(color[0], color[1], color[2], 0.22)
        cr.stroke()
    # Center dot.
    cr.new_sub_path()
    cr.arc(cx, base_y - size * 0.04, max(1.1, size * 0.085), 0, 2 * math.pi)
    cr.set_source_rgba(*(color if connected else (1.0, 0.35, 0.35, 0.85)))
    cr.fill()
    if not connected:
        cr.set_source_rgba(1.0, 0.35, 0.35, 0.9)
        cr.set_line_width(1.3)
        cr.move_to(cx - size * 0.38, cy - size * 0.38)
        cr.line_to(cx + size * 0.38, cy + size * 0.38)
        cr.stroke()
    cr.restore()


def draw_battery_icon(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    percent: float,
    charging: bool = False,
    present: bool = True,
) -> None:
    cr.save()
    body_w = w - 3.0
    if not present:
        # AC plug icon fallback for desktops.
        cr.set_source_rgba(0.65, 0.78, 1.0, 0.88)
        rounded_rect(cr, x, y, body_w, h, 3.0)
        cr.set_line_width(1.2)
        cr.stroke()
        cr.new_sub_path()
        cr.arc(x + body_w / 2, y + h / 2, 2.2, 0, 2 * math.pi)
        cr.fill()
        cr.restore()
        return

    pct = max(0.0, min(100.0, percent))
    if charging:
        fill_col = (0.19, 0.82, 0.35, 0.95)
    elif pct <= 20:
        fill_col = (1.0, 0.27, 0.23, 0.95)
    elif pct <= 35:
        fill_col = (1.0, 0.62, 0.04, 0.95)
    else:
        fill_col = (0.95, 0.96, 0.98, 0.92)

    # Outer shell
    rounded_rect(cr, x + 0.5, y + 0.5, body_w - 1.0, h - 1.0, 3.2)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.42)
    cr.set_line_width(1.1)
    cr.stroke()

    # Terminal cap
    rounded_rect(cr, x + body_w + 0.8, y + h * 0.28, 2.0, h * 0.44, 0.9)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.42)
    cr.fill()

    # Fill level
    pad = 2.1
    inner_w = max(0.0, (body_w - pad * 2) * (pct / 100.0))
    if inner_w > 0.6:
        rounded_rect(cr, x + pad, y + pad, inner_w, h - pad * 2, 1.6)
        cr.set_source_rgba(*fill_col)
        cr.fill()

    # Charging bolt overlay
    if charging:
        cx, cy = x + body_w / 2.0, y + h / 2.0
        cr.move_to(cx + 0.8, cy - h * 0.36)
        cr.line_to(cx - 2.6, cy + 0.3)
        cr.line_to(cx + 0.2, cy + 0.3)
        cr.line_to(cx - 1.0, cy + h * 0.36)
        cr.line_to(cx + 2.8, cy - 0.5)
        cr.line_to(cx + 0.0, cy - 0.5)
        cr.close_path()
        cr.set_source_rgba(0.05, 0.12, 0.06, 0.92)
        cr.fill()
    cr.restore()


def draw_audio_icon(
    cr: cairo.Context,
    cx: float,
    cy: float,
    size: float,
    volume: int,
    muted: bool,
    available: bool = True,
    color: Tuple[float, float, float, float] = (1, 1, 1, 0.92),
) -> None:
    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    col = color if available else (color[0], color[1], color[2], 0.35)
    # Speaker cone
    cr.move_to(cx - size * 0.42, cy - size * 0.18)
    cr.line_to(cx - size * 0.20, cy - size * 0.18)
    cr.line_to(cx + size * 0.05, cy - size * 0.40)
    cr.line_to(cx + size * 0.05, cy + size * 0.40)
    cr.line_to(cx - size * 0.20, cy + size * 0.18)
    cr.line_to(cx - size * 0.42, cy + size * 0.18)
    cr.close_path()
    cr.set_source_rgba(*col)
    cr.fill()

    if muted or not available or volume <= 0:
        cr.set_source_rgba(1.0, 0.38, 0.34, 0.92 if muted else 0.55)
        cr.set_line_width(1.5)
        cr.move_to(cx + size * 0.19, cy - size * 0.20)
        cr.line_to(cx + size * 0.48, cy + size * 0.20)
        cr.move_to(cx + size * 0.48, cy - size * 0.20)
        cr.line_to(cx + size * 0.19, cy + size * 0.20)
        cr.stroke()
    else:
        cr.set_line_width(1.3)
        cr.set_source_rgba(*col)
        cr.new_sub_path()
        cr.arc(cx + size * 0.08, cy, size * 0.24, -math.pi * 0.34, math.pi * 0.34)
        cr.stroke()
        if volume > 45:
            cr.new_sub_path()
            cr.arc(cx + size * 0.08, cy, size * 0.42, -math.pi * 0.36, math.pi * 0.36)
            cr.stroke()
    cr.restore()


def draw_ring_gauge(
    cr: cairo.Context,
    cx: float,
    cy: float,
    radius: float,
    thickness: float,
    percent: float,
    accent_rgba: Tuple[float, float, float, float],
    value_text: str,
    label_text: str,
    font_family: str = "Inter",
) -> None:
    """Draw an Apple-style circular activity gauge with crisp centered value."""
    cr.save()
    pct = max(0.0, min(100.0, percent))
    # Track
    cr.set_line_width(thickness)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.new_sub_path()
    cr.arc(cx, cy, radius, 0, 2 * math.pi)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.11)
    cr.stroke()

    # Active arc
    if pct > 0.2:
        start = -math.pi / 2.0
        end = start + (pct / 100.0) * 2 * math.pi
        cr.new_sub_path()
        cr.arc(cx, cy, radius, start, end)
        cr.set_source_rgba(*accent_rgba)
        cr.stroke()

    # Center text
    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(max(10.0, radius * 0.44))
    ext = cr.text_extents(value_text)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.96)
    cr.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + ext.height / 2.0 - (radius * 0.20))
    cr.show_text(value_text)

    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(max(8.0, radius * 0.25))
    lext = cr.text_extents(label_text)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.58)
    cr.move_to(cx - lext.width / 2.0 - lext.x_bearing, cy + radius * 0.40)
    cr.show_text(label_text)
    cr.restore()


def draw_sparkline(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    values: List[float],
    color_rgba: Tuple[float, float, float, float],
    max_val: float = 100.0,
) -> None:
    """Draw a smooth area sparkline chart."""
    if not values or len(values) < 2:
        return
    cr.save()
    rounded_rect(cr, x, y, w, h, 8.0)
    cr.set_source_rgba(0.0, 0.0, 0.0, 0.24)
    cr.fill_preserve()
    cr.clip()
    cr.new_path()

    # Subtle horizontal gridlines
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.05)
    cr.set_line_width(0.8)
    for frac in (0.25, 0.5, 0.75):
        gy = y + h * frac
        cr.move_to(x, gy)
        cr.line_to(x + w, gy)
        cr.stroke()

    n = len(values)
    step_x = w / float(max(1, n - 1))
    pts = [
        (x + i * step_x, y + h - max(0.0, min(1.0, v / max_val)) * (h - 6.0) - 3.0)
        for i, v in enumerate(values)
    ]

    # Gradient fill under curve
    cr.move_to(pts[0][0], y + h)
    for px, py in pts:
        cr.line_to(px, py)
    cr.line_to(pts[-1][0], y + h)
    cr.close_path()
    grad = cairo.LinearGradient(x, y, x, y + h)
    grad.add_color_stop_rgba(0.0, color_rgba[0], color_rgba[1], color_rgba[2], 0.35)
    grad.add_color_stop_rgba(1.0, color_rgba[0], color_rgba[1], color_rgba[2], 0.02)
    cr.set_source(grad)
    cr.fill()

    # Top line
    cr.move_to(*pts[0])
    for px, py in pts[1:]:
        cr.line_to(px, py)
    cr.set_source_rgba(*color_rgba)
    cr.set_line_width(1.6)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.stroke()
    cr.restore()


def draw_progress_bar(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    ratio: float,
    fill_rgba: Tuple[float, float, float, float],
    knob: bool = False,
) -> None:
    r = max(0.0, min(1.0, ratio))
    rounded_rect(cr, x, y, w, h, h / 2.0)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.14)
    cr.fill()
    fw = w * r
    if fw > 1.0:
        rounded_rect(cr, x, y, fw, h, h / 2.0)
        cr.set_source_rgba(*fill_rgba)
        cr.fill()
    if knob:
        kx = x + fw
        ky = y + h / 2.0
        cr.new_sub_path()
        cr.arc(kx, ky, h * 0.85, 0, 2 * math.pi)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.96)
        cr.fill()


def draw_equalizer(
    cr: cairo.Context,
    x: float,
    y: float,
    h: float,
    phase: float,
    playing: bool,
    color_rgba: Tuple[float, float, float, float],
) -> None:
    """Mini 4-bar equalizer badge for active media playback."""
    cr.save()
    bar_w = 2.4
    gap = 2.2
    for i in range(4):
        if playing:
            amp = 0.28 + 0.72 * abs(math.sin(phase * 2.2 + i * 1.15))
        else:
            amp = 0.26 + (0.14 if i in (1, 2) else 0.0)
        bh = max(3.0, h * amp)
        bx = x + i * (bar_w + gap)
        by = y + (h - bh) / 2.0
        rounded_rect(cr, bx, by, bar_w, bh, 1.2)
        cr.set_source_rgba(*color_rgba)
        cr.fill()
    cr.restore()


def draw_settings_gear(
    cr: cairo.Context,
    cx: float,
    cy: float,
    r: float,
    color: Tuple[float, float, float, float] = (1, 1, 1, 0.78),
) -> None:
    cr.save()
    cr.set_source_rgba(*color)
    cr.set_line_width(1.3)
    teeth = 8
    for i in range(teeth):
        ang = (2 * math.pi * i) / teeth
        cr.move_to(cx + math.cos(ang) * r * 0.72, cy + math.sin(ang) * r * 0.72)
        cr.line_to(cx + math.cos(ang) * r, cy + math.sin(ang) * r)
        cr.stroke()
    cr.new_sub_path()
    cr.arc(cx, cy, r * 0.62, 0, 2 * math.pi)
    cr.stroke()
    cr.new_sub_path()
    cr.arc(cx, cy, r * 0.26, 0, 2 * math.pi)
    cr.fill()
    cr.restore()


def draw_media_button(
    cr: cairo.Context,
    kind: str,
    cx: float,
    cy: float,
    size: float,
    color: Tuple[float, float, float, float] = (1, 1, 1, 0.94),
) -> None:
    cr.save()
    cr.set_source_rgba(*color)
    if kind == "play":
        cr.move_to(cx - size * 0.28, cy - size * 0.42)
        cr.line_to(cx + size * 0.40, cy)
        cr.line_to(cx - size * 0.28, cy + size * 0.42)
        cr.close_path()
        cr.fill()
    elif kind == "pause":
        bw = size * 0.22
        rounded_rect(cr, cx - size * 0.30, cy - size * 0.40, bw, size * 0.80, 1.5)
        cr.fill()
        rounded_rect(cr, cx + size * 0.08, cy - size * 0.40, bw, size * 0.80, 1.5)
        cr.fill()
    elif kind == "prev":
        cr.move_to(cx + size * 0.32, cy - size * 0.34)
        cr.line_to(cx - size * 0.14, cy)
        cr.line_to(cx + size * 0.32, cy + size * 0.34)
        cr.close_path()
        cr.fill()
        rounded_rect(cr, cx - size * 0.32, cy - size * 0.34, size * 0.14, size * 0.68, 1.0)
        cr.fill()
    elif kind == "next":
        cr.move_to(cx - size * 0.32, cy - size * 0.34)
        cr.line_to(cx + size * 0.14, cy)
        cr.line_to(cx - size * 0.32, cy + size * 0.34)
        cr.close_path()
        cr.fill()
        rounded_rect(cr, cx + size * 0.18, cy - size * 0.34, size * 0.14, size * 0.68, 1.0)
        cr.fill()
    cr.restore()


def draw_bluetooth_icon(
    cr: cairo.Context,
    cx: float,
    cy: float,
    size: float,
    powered: bool,
    connected: bool = False,
    color: Tuple[float, float, float, float] = (1, 1, 1, 0.92),
) -> None:
    """Draw a crisp vector Bluetooth rune icon."""
    cr.save()
    col = (0.36, 0.65, 1.0, 0.98) if (powered and connected) else (color if powered else (color[0], color[1], color[2], 0.34))
    cr.set_source_rgba(*col)
    cr.set_line_width(max(1.25, size * 0.11))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    h = size * 0.44
    w = size * 0.25
    cr.new_path()
    cr.move_to(cx - w, cy - h * 0.48)
    cr.line_to(cx + w, cy + h * 0.48)
    cr.line_to(cx, cy + h)
    cr.line_to(cx, cy - h)
    cr.line_to(cx + w, cy - h * 0.48)
    cr.line_to(cx - w, cy + h * 0.48)
    cr.stroke()
    cr.restore()


def draw_lock_icon(
    cr: cairo.Context,
    cx: float,
    cy: float,
    size: float,
    color: Tuple[float, float, float, float] = (1, 1, 1, 0.90),
) -> None:
    cr.save()
    cr.set_source_rgba(*color)
    cr.set_line_width(max(1.2, size * 0.11))
    cr.new_sub_path()
    cr.arc(cx, cy - size * 0.14, size * 0.20, math.pi, 0)
    cr.stroke()
    rounded_rect(cr, cx - size * 0.30, cy - size * 0.10, size * 0.60, size * 0.46, 2.5)
    cr.fill()
    cr.restore()


def draw_power_icon(
    cr: cairo.Context,
    cx: float,
    cy: float,
    size: float,
    color: Tuple[float, float, float, float] = (1.0, 0.42, 0.38, 0.94),
) -> None:
    cr.save()
    cr.set_source_rgba(*color)
    cr.set_line_width(max(1.3, size * 0.12))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.new_sub_path()
    cr.arc(cx, cy + size * 0.04, size * 0.34, -math.pi * 0.28, math.pi * 1.28)
    cr.stroke()
    cr.move_to(cx, cy - size * 0.38)
    cr.line_to(cx, cy - size * 0.02)
    cr.stroke()
    cr.restore()


def ellipsize(cr: cairo.Context, text: str, max_width: float) -> str:
    """Truncate text smoothly to fit inside max_width pixels."""
    if not text:
        return ""
    if cr.text_extents(text).width <= max_width:
        return text
    ell = "…"
    lo, hi = 0, len(text)
    best = ""
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = text[:mid].rstrip() + ell
        if cr.text_extents(cand).width <= max_width:
            best = cand
            lo = mid + 1
        else:
            hi = mid - 1
    return best or ell
