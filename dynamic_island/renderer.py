"""Cairo rendering routines for Dynamic Island (collapsed pill, notification, expanded tabs)."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Callable, List, Tuple

import cairo

from dynamic_island.geometry import HitRegion
from dynamic_island.network_monitor import format_speed
from dynamic_island.widgets import (
    draw_audio_icon,
    draw_battery_icon,
    draw_bluetooth_icon,
    draw_equalizer,
    draw_glass_card,
    draw_lock_icon,
    draw_media_button,
    draw_power_icon,
    draw_progress_bar,
    draw_ring_gauge,
    draw_settings_gear,
    draw_sparkline,
    draw_wifi_icon,
    ellipsize,
    rounded_rect,
)

TABS = ("overview", "system", "network", "media")


def card_title(cr: cairo.Context, x: float, y: float, text: str, font_family: str) -> None:
    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(9.5)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.48)
    cr.move_to(x, y)
    cr.show_text(text)


def draw_collapsed(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    cfg,
    net,
    bat,
    bt_s,
    aud,
    med,
    eq_phase: float,
    accent: Tuple[float, float, float, float],
    font_family: str,
    hit_regions: List[HitRegion],
    on_toggle_mute: Callable[[], None],
) -> None:
    cy = y + h / 2.0
    pad_x = 15.0
    now = datetime.now()
    fmt = "%H:%M:%S" if cfg.get("dynamic_island", "show_seconds", False) else (
        "%H:%M" if cfg.get("dynamic_island", "use_24h_clock", False) else "%-I:%M %p"
    )
    time_str = now.strftime(fmt)
    date_str = now.strftime("%a %b %-d")

    lx = x + pad_x
    if cfg.get("dynamic_island", "show_media_pill", True) and med.available and med.status == "Playing":
        draw_equalizer(cr, lx, cy - 7, 14, eq_phase, True, accent)
        lx += 24.0

    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(14.0)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.96)
    te = cr.text_extents(time_str)
    cr.move_to(lx, cy + te.height / 2.0 - 0.5)
    cr.show_text(time_str)
    lx += te.x_advance + 10.0

    if cfg.get("dynamic_island", "show_date", True):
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
        hit_regions.append(
            HitRegion("collapsed_mute", rx - 4.0, y + 4.0, (vol_right - rx) + 8.0, h - 8.0, lambda *_: on_toggle_mute())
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

    if bt_s.available:
        draw_bluetooth_icon(cr, rx - 6.0, cy, 14.0, bt_s.powered, bool(bt_s.connected_device))


def draw_notification(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    notif,
    remaining_ratio: float,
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

    cr.new_sub_path()
    cr.arc(x + 28, cy, 13, 0, 2 * math.pi)
    cr.set_source_rgba(col[0], col[1], col[2], 0.22)
    cr.fill()
    cr.new_sub_path()
    cr.arc(x + 28, cy, 5.5, 0, 2 * math.pi)
    cr.set_source_rgba(*col)
    cr.fill()

    tx = x + 52
    max_tw = w - 76 - (96 if notif.progress is not None else 0)
    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(12.8)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.96)
    cr.move_to(tx, cy - (3.5 if notif.body else -4.5))
    cr.show_text(ellipsize(cr, notif.title, max_tw))

    if notif.body:
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.8)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.65)
        cr.move_to(tx, cy + 12.5)
        cr.show_text(ellipsize(cr, notif.body, max_tw))

    if notif.progress is not None:
        draw_progress_bar(cr, x + w - 108, cy - 3.5, 86, 7.0, notif.progress, col)

    draw_progress_bar(cr, x + 22, y + h - 4.0, w - 44, 2.0, remaining_ratio, (col[0], col[1], col[2], 0.72))


def draw_expanded(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    cfg,
    active_tab: str,
    sys_s,
    net,
    bat,
    bt_s,
    aud,
    med,
    eq_phase: float,
    accent: Tuple[float, float, float, float],
    font_family: str,
    hit_regions: List[HitRegion],
    callbacks: dict,
) -> None:
    pad = 18.0
    now = datetime.now()
    fmt = "%H:%M" if cfg.get("dynamic_island", "use_24h_clock", False) else "%-I:%M"
    time_txt = now.strftime(fmt)
    ampm = "" if cfg.get("dynamic_island", "use_24h_clock", False) else now.strftime(" %p")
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

    btn_y = y + 18
    collapse_x = x + w - pad - 28
    settings_x = collapse_x - 34

    rounded_rect(cr, settings_x, btn_y, 28, 28, 9)
    cr.set_source_rgba(1, 1, 1, 0.08)
    cr.fill()
    draw_settings_gear(cr, settings_x + 14, btn_y + 14, 7.2, (1, 1, 1, 0.85))
    hit_regions.append(HitRegion("settings", settings_x, btn_y, 28, 28, lambda *_: callbacks["settings"]()))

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
    hit_regions.append(HitRegion("collapse", collapse_x, btn_y, 28, 28, lambda *_: callbacks["collapse"]()))

    tab_w = 72.0
    tab_h = 26.0
    tabs_total_w = tab_w * len(TABS) + 6.0
    tabs_x = x + w - pad - 76 - tabs_total_w
    if tabs_x < x + 190:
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
        active = tab == active_tab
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
        hit_regions.append(HitRegion(f"tab_{tab}", tx, tabs_y, tab_w, tab_h, lambda _x, _y, t=tab: callbacks["switch_tab"](t)))

    content_h = h - (content_y - y) - pad
    cx = x + pad
    cw = w - pad * 2

    if active_tab == "overview":
        qc_h = 44.0
        _draw_tab_overview(cr, cx, content_y, cw, content_h - qc_h - 10.0, sys_s, net, bat, aud, med, eq_phase, accent, font_family, hit_regions, callbacks)
        _draw_quick_controls(cr, cx, content_y + content_h - qc_h, cw, qc_h, net, bt_s, aud, accent, font_family, hit_regions, callbacks)
    elif active_tab == "system":
        _draw_tab_system(cr, cx, content_y, cw, content_h, sys_s, bat, accent, font_family)
    elif active_tab == "network":
        _draw_tab_network(cr, cx, content_y, cw, content_h, net, bt_s, accent, font_family, hit_regions, callbacks)
    else:
        _draw_tab_media(cr, cx, content_y, cw, content_h, aud, med, eq_phase, accent, font_family, hit_regions, callbacks)


def _draw_tab_overview(cr, x, y, w, h, sys_s, net, bat, aud, med, eq_phase, accent, font_family, hit_regions, callbacks) -> None:
    gap = 12.0
    top_h = h * 0.57
    bot_h = h - top_h - gap
    left_w = w * 0.56
    right_w = w - left_w - gap

    draw_glass_card(cr, x, y, left_w, top_h, 16)
    card_title(cr, x + 14, y + 21, "SYSTEM", font_family)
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

    nx = x + left_w + gap
    draw_glass_card(cr, nx, y, right_w, top_h, 16)
    card_title(cr, nx + 14, y + 21, "NETWORK & POWER", font_family)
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

    by = y + top_h + gap
    aud_w = w * 0.46
    med_w = w - aud_w - gap

    draw_glass_card(cr, x, by, aud_w, bot_h, 16)
    card_title(cr, x + 14, by + 21, "AUDIO", font_family)
    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(11.0)
    cr.set_source_rgba(1, 1, 1, 0.85)
    vtxt = "Muted" if aud.muted else (f"{aud.volume_percent}%" if aud.available else "N/A")
    ve = cr.text_extents(vtxt)
    cr.move_to(x + aud_w - 14 - ve.width, by + 21)
    cr.show_text(vtxt)

    draw_audio_icon(cr, x + 24, by + bot_h * 0.60, 17, aud.volume_percent, aud.muted, aud.available)
    hit_regions.append(HitRegion("mute", x + 10, by + bot_h * 0.40, 28, 32, lambda *_: callbacks["mute"]()))

    sl_x, sl_y, sl_w, sl_h = x + 46, by + bot_h * 0.60 - 4, aud_w - 62, 8.0
    vol_ratio = 0.0 if (aud.muted or not aud.available) else min(1.0, aud.volume_percent / 100.0)
    draw_progress_bar(cr, sl_x, sl_y, sl_w, sl_h, vol_ratio, accent, knob=aud.available)
    hit_regions.append(
        HitRegion("volume_slider", sl_x - 4, sl_y - 12, sl_w + 8, sl_h + 24, lambda mx, _my, sx=sl_x, sw=sl_w: callbacks["set_vol"](mx, sx, sw))
    )

    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(9.8)
    cr.set_source_rgba(1, 1, 1, 0.52)
    cr.move_to(x + 14, by + bot_h - 11)
    cr.show_text(ellipsize(cr, aud.output_device, aud_w - 28))

    mx = x + aud_w + gap
    draw_glass_card(cr, mx, by, med_w, bot_h, 16, highlight=med.available and med.status == "Playing")
    card_title(cr, mx + 14, by + 21, med.player_name.upper() if med.available else "MEDIA", font_family)
    if med.available:
        draw_equalizer(cr, mx + med_w - 34, by + 11, 12, eq_phase, med.status == "Playing", accent)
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
        hit_regions.append(HitRegion("m_prev", bx_play - 40, bc_y - 16, 24, 32, lambda *_: callbacks["media"]("prev")))
        hit_regions.append(HitRegion("m_play", bx_play - 14, bc_y - 16, 28, 32, lambda *_: callbacks["media"]("play")))
        hit_regions.append(HitRegion("m_next", bx_play + 16, bc_y - 16, 24, 32, lambda *_: callbacks["media"]("next")))
    else:
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11.4)
        cr.set_source_rgba(1, 1, 1, 0.50)
        cr.move_to(mx + 14, by + bot_h * 0.60 + 4)
        cr.show_text("Nothing playing · MPRIS2 ready")


def _draw_tab_system(cr, x, y, w, h, sys_s, bat, accent, font_family) -> None:
    gap = 12.0
    left_w = (w - gap) * 0.5
    right_w = w - left_w - gap

    draw_glass_card(cr, x, y, left_w, h * 0.66, 16)
    card_title(cr, x + 14, y + 21, f"CPU USAGE · {sys_s.cpu_cores} CORES", font_family)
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

    rx = x + left_w + gap
    draw_glass_card(cr, rx, y, right_w, h * 0.66, 16)
    card_title(cr, rx + 14, y + 21, "MEMORY", font_family)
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

    by = y + h * 0.66 + gap
    bh = h - h * 0.66 - gap
    draw_glass_card(cr, x, by, w, bh, 16)
    card_title(cr, x + 14, by + 20, "STORAGE & LOAD", font_family)
    draw_progress_bar(cr, x + 14, by + 32, w * 0.55, 8.0, sys_s.disk_percent / 100.0, (0.72, 0.44, 1.0, 1.0))
    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(10.6)
    cr.set_source_rgba(1, 1, 1, 0.72)
    cr.move_to(x + 14, by + 56)
    cr.show_text(f"Root (/): {sys_s.disk_used_gb:.1f} GB used of {sys_s.disk_total_gb:.1f} GB ({sys_s.disk_percent:.0f}%)")
    cr.move_to(x + w * 0.62, by + 40)
    cr.show_text(f"Load avg (1m): {sys_s.load_avg_1m:.2f}")
    cr.move_to(x + w * 0.62, by + 56)
    cr.show_text(f"Battery: {bat.percent:.0f}% ({bat.status})" if bat.present else "Power: AC Desktop")


def _draw_tab_network(cr, x, y, w, h, net, bt_s, accent, font_family, hit_regions, callbacks) -> None:
    draw_glass_card(cr, x, y, w, h * 0.56, 16)
    card_title(cr, x + 14, y + 22, "CONNECTION DETAILS", font_family)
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
    card_title(cr, x + 14, by + 22, "DOWNLOAD SPEED", font_family)
    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(24)
    cr.set_source_rgba(0.20, 0.82, 0.50, 0.96)
    cr.move_to(x + 14, by + bh * 0.68)
    cr.show_text(f"↓ {format_speed(net.rx_bytes_per_sec)}")

    draw_glass_card(cr, x + cw + gap, by, cw, bh, 16)
    card_title(cr, x + cw + gap + 14, by + 22, "UPLOAD SPEED", font_family)
    cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(24)
    cr.set_source_rgba(*accent)
    cr.move_to(x + cw + gap + 14, by + bh * 0.68)
    cr.show_text(f"↑ {format_speed(net.tx_bytes_per_sec)}")

    bt_label = f"BT: {'On' if bt_s.powered else 'Off'}" if bt_s.available else "BT: N/A"
    for idx, (label, fn) in enumerate((
        ("Manage Wi-Fi", lambda: callbacks["launch"](["nm-connection-editor"])),
        (bt_label, callbacks["toggle_bt"]),
        ("BT Devices", lambda: callbacks["launch"](["blueman-manager"])),
    )):
        bx = x + w - 16 - (3 - idx) * 98 + 8
        bw = 90.0
        bh_btn = 26.0
        by_btn = y + 16
        rounded_rect(cr, bx, by_btn, bw, bh_btn, 9)
        active_bt = idx == 1 and bt_s.powered
        cr.set_source_rgba(*((accent[0], accent[1], accent[2], 0.72) if active_bt else (1.0, 1.0, 1.0, 0.10)))
        cr.fill()
        cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10.0)
        ext = cr.text_extents(label)
        cr.set_source_rgba(1, 1, 1, 0.94)
        cr.move_to(bx + (bw - ext.width) / 2.0 - ext.x_bearing, by_btn + 17)
        cr.show_text(label)
        hit_regions.append(HitRegion(f"net_btn_{idx}", bx, by_btn, bw, bh_btn, lambda _x, _y, f=fn: f()))


def _draw_tab_media(cr, x, y, w, h, aud, med, eq_phase, accent, font_family, hit_regions, callbacks) -> None:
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
    draw_equalizer(cr, x + 16 + art_sz / 2 - 9, y + 16 + art_sz / 2 - 14, 28, eq_phase, med.status == "Playing", (1, 1, 1, 0.94))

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
    hit_regions.append(HitRegion("m_prev", bx_c - 56, bc_y - 18, 28, 36, lambda *_: callbacks["media"]("prev")))
    hit_regions.append(HitRegion("m_play", bx_c - 18, bc_y - 18, 36, 36, lambda *_: callbacks["media"]("play")))
    hit_regions.append(HitRegion("m_next", bx_c + 28, bc_y - 18, 28, 36, lambda *_: callbacks["media"]("next")))

    by = y + top_h + gap
    bh = h - top_h - gap
    draw_glass_card(cr, x, by, w, bh, 16)
    card_title(cr, x + 14, by + 22, f"AUDIO OUTPUT · {aud.backend.upper()}", font_family)
    draw_audio_icon(cr, x + 28, by + bh * 0.62, 20, aud.volume_percent, aud.muted, aud.available)
    hit_regions.append(HitRegion("mute", x + 12, by + bh * 0.4, 34, 34, lambda *_: callbacks["mute"]()))
    sl_x, sl_y, sl_w, sl_h = x + 54, by + bh * 0.62 - 4, w - 130, 8.0
    vol_ratio = 0.0 if (aud.muted or not aud.available) else min(1.0, aud.volume_percent / 100.0)
    draw_progress_bar(cr, sl_x, sl_y, sl_w, sl_h, vol_ratio, accent, knob=aud.available)
    hit_regions.append(
        HitRegion("volume_slider", sl_x - 4, sl_y - 12, sl_w + 8, sl_h + 24, lambda mx, _my, sx=sl_x, sw=sl_w: callbacks["set_vol"](mx, sx, sw))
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


def _draw_quick_controls(cr, x, y, w, h, net, bt_s, aud_s, accent, font_family, hit_regions, callbacks) -> None:
    gap = 8.0
    buttons = [
        ("wifi", "Wi-Fi", net.connected, callbacks["toggle_wifi"]),
        ("bt", "Bluetooth", bt_s.powered, callbacks["toggle_bt"]),
        ("audio", "Muted" if aud_s.muted else (f"{aud_s.volume_percent}%" if aud_s.available else "Sound"), aud_s.available and not aud_s.muted, callbacks["mute"]),
        ("lock", "Lock", False, lambda: callbacks["launch"](["xflock4"])),
        ("power", "Power", False, lambda: callbacks["launch"](["xfce4-session-logout"])),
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
        hit_regions.append(HitRegion(f"qc_{kind}", bx, y, bw, h, lambda _x, _y, f=fn: f()))
