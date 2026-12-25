"""Dynamic accent CSS and button-state styling helpers for Control Center."""

from __future__ import annotations

import logging

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

logger = logging.getLogger("kalios.control_center.theme")


def build_accent_css(accent_mode: str, wallpaper_accent: str) -> str:
    mode = str(accent_mode or "amber").lower()
    if mode == "wallpaper":
        acc = str(wallpaper_accent or "#5B9BFF")
        fg = "#FFFFFF"
    else:
        acc = "#F5A14B"
        fg = "#1A140D"
    return (
        f".cc-orb.active {{ background-color: {acc}; color: {fg}; }}\n"
        f".cc-orb.active image {{ color: {fg}; }}\n"
        f".cc-pill-btn.active {{ background-color: {acc}; color: {fg}; }}\n"
        f"scale.cc-slider highlight {{ background-color: {acc}; }}\n"
    )


def apply_accent_css(provider: Gtk.CssProvider, accent_mode: str, wallpaper_accent: str) -> None:
    css_txt = build_accent_css(accent_mode, wallpaper_accent)
    try:
        provider.load_from_data(css_txt.encode("utf-8"))
    except (GLib.Error, ValueError) as exc:
        logger.warning("Failed applying Control Center accent CSS: %s", exc)


def set_orb_active(btn: Gtk.Button, active: bool) -> None:
    ctx = btn.get_style_context()
    if active:
        ctx.add_class("active")
    else:
        ctx.remove_class("active")
