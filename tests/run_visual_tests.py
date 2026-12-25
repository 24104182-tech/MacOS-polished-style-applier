#!/usr/bin/env python3
"""Render real GTK 3.0 + Cairo screenshots of KaliOS Sonoma components onto a Sonoma backdrop."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.config_manager import ConfigManager
from dynamic_island.audio_monitor import AudioStats
from dynamic_island.battery_monitor import BatteryStats
from dynamic_island.media_monitor import MediaInfo
from dynamic_island.network_monitor import NetworkStats
from dynamic_island.system_monitor import SystemStats
from dynamic_island.ui import DynamicIslandWindow
from settings_app.main import KaliOSSettingsWindow
from themes.wallpapers.generate_wallpaper import generate as gen_wallpaper
from top_bar.bar import FloatingTopBar


def render_widget_over_wallpaper(
    widget_draw_fn,
    wallpaper_path: Path,
    width: int,
    height: int,
    out_path: Path,
    offset_y: int = 12,
    center_x: bool = True,
) -> None:
    """Composite a real GTK/Cairo DrawingArea render directly over the Sonoma wallpaper."""
    wp_surf = cairo.ImageSurface.create_from_png(str(wallpaper_path))
    wp_w, wp_h = wp_surf.get_width(), wp_surf.get_height()

    out_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(out_surf)
    # Draw centered crop of wallpaper for realistic glass background.
    sx = (wp_w - width) / 2.0
    sy = 0.0
    ctx.set_source_surface(wp_surf, -sx, -sy)
    ctx.paint()

    # Render component into transparent surface and composite over wallpaper.
    comp_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    comp_ctx = cairo.Context(comp_surf)
    if offset_y:
        comp_ctx.translate(0, offset_y)
    widget_draw_fn(comp_ctx)
    ctx.set_source_surface(comp_surf, 0, 0)
    ctx.paint()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_surf.write_to_png(str(out_path))
    print(f"[SAVED] {out_path} ({width}x{height})")


def run() -> int:
    img_dir = PROJECT_ROOT / "assets" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate Sonoma-inspired dark aurora wallpaper.
    wp_path = img_dir / "kalios-sonoma-wallpaper.png"
    gen_wallpaper(wp_path, 1920, 1080)
    print(f"[SAVED] {wp_path} (1920x1080)")

    # 2. Initialize Dynamic Island with realistic sample stats where hardware is absent in sandbox.
    cfg = ConfigManager(Path(tempfile.mkdtemp()) / "settings.json")
    island = DynamicIslandWindow(cfg, start_expanded=False)
    island.show_all()

    # Populate sample telemetry when sandbox lacks active Wi-Fi/audio/media.
    if not island._net.connected:
        island._net = NetworkStats(
            connected=True,
            connection_type="wifi",
            interface="wlan0",
            ssid="KaliLab-5G",
            signal_percent=84,
            ip_address="192.168.1.42",
            rx_bytes_per_sec=1_482_000,
            tx_bytes_per_sec=286_000,
        )
    if not island._audio.available:
        island._audio = AudioStats(
            available=True,
            backend="pipewire",
            volume_percent=72,
            muted=False,
            output_device="Intel Ice Lake Speakers",
        )
    if not island._media.available:
        island._media = MediaInfo(
            available=True,
            player_name="Spotify",
            status="Playing",
            title="Midnight Aurora",
            artist="KaliOS Synthwave",
            album="Sonoma Sessions",
            can_control=True,
        )
    if len(set(island._sys.cpu_history)) <= 2:
        island._sys.cpu_history = [18, 22, 26, 21, 30, 35, 29, 24, 38, 42, 34, 28, 31, 40, 36, 27, 22, 25, 33, 29, 26, 31, 35, 30, 28, 24, 27, 32, 29, 25, 23, 28, 31, 26, 24, 27]
        island._sys.ram_history = [54, 54, 55, 55, 56, 56, 57, 57, 58, 58, 59, 59, 59, 60, 60, 60, 61, 61, 60, 61, 61, 62, 62, 61, 62, 62, 62, 62, 63, 63, 62, 62, 62, 62, 62, 62]

    while Gtk.events_pending():
        Gtk.main_iteration()

    # Render collapsed Dynamic Island
    w_c, h_c = island._window_canvas_size()
    island.area.set_allocation(Gdk.Rectangle())
    def draw_alloc(win, w, h, cr):
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = 0, 0, w, h
        win.area.set_allocation(rect)
        win._on_draw(win.area, cr)

    render_widget_over_wallpaper(
        lambda cr: draw_alloc(island, w_c + 120, h_c, cr),
        wp_path,
        w_c + 120,
        h_c + 34,
        img_dir / "preview_island_collapsed.png",
        offset_y=12,
    )

    # Render notification pill
    island.push_notification("KaliOS Sonoma", "Dynamic Island ready · Glass active", "info", 9000, 0.78)
    render_widget_over_wallpaper(
        lambda cr: draw_alloc(island, 540, 120, cr),
        wp_path,
        540,
        130,
        img_dir / "preview_island_notification.png",
        offset_y=10,
    )
    island.notif_mgr.clear()

    # Render expanded states (Overview, System, Network, Media)
    island._expanded = True
    island._expand_progress = 1.0
    island._content_alpha = 1.0
    for tab in ("overview", "system", "network", "media"):
        island._active_tab = tab
        render_widget_over_wallpaper(
            lambda cr: draw_alloc(island, 760, 410, cr),
            wp_path,
            760,
            424,
            img_dir / f"preview_island_expanded_{tab}.png",
            offset_y=8,
        )

    island.destroy()

    # 3. Render Floating Top Bar
    bar = FloatingTopBar(cfg)
    bar._net = island._net
    bar._bat = island._bat
    bar._audio = island._audio
    bar._active_title = "QTerminal — zsh"
    bar.show_all()
    while Gtk.events_pending():
        Gtk.main_iteration()
    render_widget_over_wallpaper(
        lambda cr: draw_alloc(bar, 1280, 44, cr),
        wp_path,
        1280,
        72,
        img_dir / "preview_top_bar.png",
        offset_y=10,
    )
    bar.destroy()

    # 4. Also instantiate & verify Settings window opens cleanly under Xvfb
    settings_win = KaliOSSettingsWindow(cfg)
    settings_win.show_all()
    while Gtk.events_pending():
        Gtk.main_iteration()
    print(f"[OK] Settings window realized: {settings_win.get_title()} ({settings_win.get_size()})")
    settings_win.destroy()

    return 0


if __name__ == "__main__":
    raise SystemExit(run())
