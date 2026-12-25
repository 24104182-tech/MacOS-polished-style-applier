"""Frosted glassmorphic Top-Right Control Center inspired by Ref 1 & Windows 11 Quick Settings."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import warnings
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from control_center.audio import AudioController
from control_center.battery import BatteryController
from control_center.bluetooth import BluetoothController
from control_center.brightness import BrightnessController
from control_center.night_light import NightLightController
from control_center.notifications import NotificationCenter
from control_center.wifi import WifiController
from core import CONTROL_CENTER_SOCKET_PATH, PROJECT_ROOT
from core.config_manager import ConfigManager
from core.process_manager import is_running, remove_pid, resolve_app_launcher_cmd, spawn_detached, write_pid
from dynamic_island.media_monitor import MediaMonitor
from dynamic_island.system_monitor import SystemMonitor
from integration.network_manager import is_airplane_mode, set_airplane_mode


def _is_dnd_enabled() -> bool:
    if not shutil.which("xfconf-query"):
        return False
    try:
        res = subprocess.run(
            ["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
            check=False,
        )
        return res.returncode == 0 and res.stdout.strip().lower() == "true"
    except (OSError, subprocess.SubprocessError):
        return False


def _set_dnd_enabled(enabled: bool) -> bool:
    if not shutil.which("xfconf-query"):
        return False
    try:
        res = subprocess.run(
            [
                "xfconf-query",
                "-c",
                "xfce4-notifyd",
                "-p",
                "/do-not-disturb",
                "-s",
                "true" if enabled else "false",
                "--create",
                "-t",
                "bool",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2.0,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _list_audio_sinks() -> List[Tuple[str, str, bool]]:
    """Return list of (name, description, is_default) via pactl."""
    if not shutil.which("pactl"):
        return []
    try:
        def_sink = subprocess.run(
            ["pactl", "get-default-sink"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout.strip()
        raw = subprocess.run(
            ["pactl", "list", "sinks"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
            check=False,
        ).stdout
        sinks: List[Tuple[str, str, bool]] = []
        for blk in raw.split("Sink #")[1:]:
            name = desc = ""
            for line in blk.splitlines():
                s = line.strip()
                if s.startswith("Name:") and not name:
                    name = s.split(":", 1)[1].strip()
                elif s.startswith("Description:") and not desc:
                    desc = s.split(":", 1)[1].strip()
            if name:
                sinks.append((name, desc or name, name == def_sink))
        return sinks
    except (OSError, subprocess.SubprocessError):
        return []


def _set_default_sink(name: str) -> bool:
    if not name or not shutil.which("pactl"):
        return False
    try:
        return (
            subprocess.run(
                ["pactl", "set-default-sink", name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2.0,
                check=False,
            ).returncode
            == 0
        )
    except (OSError, subprocess.SubprocessError):
        return False


def _load_icon_image(icon_name: str, size: int = 26) -> Gtk.Image:
    theme = Gtk.IconTheme.get_default()
    if theme:
        for cand in (icon_name, icon_name.lower(), "application-x-executable"):
            try:
                if theme.has_icon(cand):
                    pb = theme.load_icon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
                    if pb:
                        return Gtk.Image.new_from_pixbuf(pb)
            except Exception:
                continue
    return Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.LARGE_TOOLBAR)


class ControlCenterWindow(Gtk.Window):
    """Top-right frosted glass Control Center dashboard (Ref 1 + Windows Quick Settings)."""

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.cfg = config_mgr
        self.wifi = WifiController()
        self.bt = BluetoothController()
        self.audio = AudioController()
        self.bright = BrightnessController()
        self.night = NightLightController()
        self.bat = BatteryController()
        self.notifs = NotificationCenter()
        self.media = MediaMonitor()
        self.sys_mon = SystemMonitor()
        self.sys_mon.read()  # Prime CPU delta baseline so first open shows real CPU %

        self._updating_sliders = False
        self._drawer_mode = "notifs"  # "notifs", "wifi", "bt", "audio"
        self._dnd_on = False
        self._audio_muted = False
        self._audio_vol = 0
        self._wifi_on = False
        self._wifi_ssid = ""
        self._bt_on = False
        self._air_on = False
        self._dialog_open = False
        self._shown_at = 0.0
        self._last_hidden_at = 0.0
        self._first_cpu_prime_ts = time.monotonic()
        self._last_clock_str = ""
        self._pending_vol: Optional[int] = None
        self._vol_worker_active = False
        self._vol_lock = threading.Lock()
        self._pending_bri: Optional[int] = None
        self._bri_worker_active = False
        self._bri_lock = threading.Lock()

        self._setup_window()
        self._build_ui()
        self.refresh_async()
        GLib.timeout_add(1000, self._tick_clock)

    def _setup_window(self) -> None:
        self.set_name("kalios-control-center")
        self.set_title("KaliOS Control Center")
        self.set_role("kalios-control-center")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            self.set_wmclass("kalios-control-center", "KaliOS-Control-Center")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.stick()
        self.set_app_paintable(True)
        self.set_type_hint(Gdk.WindowTypeHint.NORMAL)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)

        css_path = Path(__file__).parent / "styles.css"
        css = Gtk.CssProvider()
        if css_path.is_file():
            css.load_from_path(str(css_path))
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self._accent_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(screen, self._accent_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self._apply_accent_css()

        self.connect("key-press-event", self._on_key)
        self.connect("focus-out-event", self._on_focus_out)
        self.connect("realize", lambda *_: self._reposition())

    def _reposition(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        mon = display.get_primary_monitor() or (display.get_monitor(0) if display.get_n_monitors() > 0 else None)
        if mon is None:
            return
        g = mon.get_geometry()
        pos = str(self.cfg.get("control_center", "position", "top-right")).lower()
        w = max(580, min(680, g.width - 36))
        self.set_size_request(w, -1)
        ww, wh = self.get_size()
        ww = max(ww, w)
        mr = int(self.cfg.get("control_center", "right_margin", 14))
        if pos == "bottom-right":
            mb = int(self.cfg.get("control_center", "bottom_margin", 82))
            self.move(g.x + g.width - ww - mr, g.y + g.height - max(wh, 460) - mb)
        else:
            top_y = int(self.cfg.get("control_center", "top_margin", 50))
            self.move(g.x + g.width - ww - mr, g.y + top_y)

    # ---------------- UI Construction (Ref 1 Frosted Dashboard) ----------------

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.get_style_context().add_class("cc-root")
        root.set_margin_top(4)
        root.set_margin_bottom(4)
        root.set_margin_start(4)
        root.set_margin_end(4)
        self.add(root)

        # 1. Top Status Summary Pill
        topbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        topbar.get_style_context().add_class("cc-topbar")
        self._tb_clock = Gtk.Label(label="--:--")
        self._tb_clock.get_style_context().add_class("cc-topbar-item")
        topbar.pack_start(self._tb_clock, False, False, 0)

        self._tb_bat = Gtk.Label(label="⚡ --%")
        self._tb_bat.get_style_context().add_class("cc-topbar-item")
        topbar.pack_start(self._tb_bat, False, False, 0)

        self._tb_audio = Gtk.Label(label="🔊 --%")
        self._tb_audio.get_style_context().add_class("cc-topbar-item")
        topbar.pack_start(self._tb_audio, False, False, 0)

        self._tb_wifi = Gtk.Label(label="Wi-Fi")
        self._tb_wifi.get_style_context().add_class("cc-topbar-item")
        topbar.pack_start(self._tb_wifi, False, False, 0)

        self._tb_bt = Gtk.Label(label="BT")
        self._tb_bt.get_style_context().add_class("cc-topbar-item")
        topbar.pack_start(self._tb_bt, False, False, 0)

        close_btn = Gtk.Button(label="✕")
        close_btn.get_style_context().add_class("cc-pill-btn")
        close_btn.get_style_context().add_class("small")
        close_btn.connect("clicked", lambda *_: self.hide())
        topbar.pack_end(close_btn, False, False, 0)

        help_btn = Gtk.Button(label="?")
        help_btn.set_tooltip_text("Shortcuts & Gestures Cheat-Sheet")
        help_btn.get_style_context().add_class("cc-pill-btn")
        help_btn.get_style_context().add_class("small")
        help_btn.connect("clicked", lambda *_: self._launch_and_hide([sys.executable, "-m", "settings_app.shortcuts_dialog"], cwd=str(PROJECT_ROOT)))
        topbar.pack_end(help_btn, False, False, 0)

        acc_btn = Gtk.Button(label="◐")
        acc_btn.set_tooltip_text("Toggle accent: Amber / Follow Wallpaper")
        acc_btn.get_style_context().add_class("cc-pill-btn")
        acc_btn.get_style_context().add_class("small")
        acc_btn.connect("clicked", self._toggle_accent_mode)
        topbar.pack_end(acc_btn, False, False, 0)
        root.pack_start(topbar, False, False, 0)

        # 2. Two-Column Dashboard Grid
        cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        cols.set_homogeneous(False)
        root.pack_start(cols, True, True, 0)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        left.set_size_request(248, -1)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        cols.pack_start(left, False, False, 0)
        cols.pack_start(right, True, True, 0)

        # --- LEFT COLUMN ---
        # Recent Apps Card
        apps_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        apps_card.get_style_context().add_class("cc-panel")
        apps_title = Gtk.Label(label="RECENT APPS", xalign=0.5)
        apps_title.get_style_context().add_class("cc-card-title")
        apps_card.pack_start(apps_title, False, False, 0)
        apps_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        apps_row.set_halign(Gtk.Align.CENTER)
        for label, icon_name, cmd in (
            ("Browser", "firefox-esr", ["firefox-esr"]),
            ("Files", "system-file-manager", ["thunar"]),
            ("Terminal", "org.xfce.terminalemulator", ["qterminal"]),
        ):
            ab = Gtk.Button()
            ab.set_tooltip_text(label)
            ab.get_style_context().add_class("cc-app-btn")
            ab.add(_load_icon_image(icon_name, 26))
            ab.connect("clicked", lambda _b, c=cmd: self._launch_and_hide(c))
            apps_row.pack_start(ab, False, False, 0)
        apps_card.pack_start(apps_row, False, False, 0)
        all_apps_btn = Gtk.Button(label="All apps")
        all_apps_btn.set_halign(Gtk.Align.CENTER)
        all_apps_btn.get_style_context().add_class("cc-pill-btn")
        all_apps_btn.connect("clicked", lambda *_: self._launch_and_hide(resolve_app_launcher_cmd()))
        apps_card.pack_start(all_apps_btn, False, False, 0)
        left.pack_start(apps_card, False, False, 0)

        # Media Player Card (MPRIS2)
        media_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        media_card.get_style_context().add_class("cc-panel")
        self._media_art_box = Gtk.Box()
        self._media_art_box.get_style_context().add_class("cc-media-art")
        self._media_art_box.set_valign(Gtk.Align.CENTER)
        self._last_art_url = ""
        note = Gtk.Label(label="♪")
        note.set_markup("<span size='x-large' foreground='#FFFFFF'>♪</span>")
        self._media_art_box.pack_start(note, True, True, 0)
        media_card.pack_start(self._media_art_box, False, False, 0)

        m_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._media_player_lbl = Gtk.Label(label="MEDIA", xalign=0.0)
        self._media_player_lbl.get_style_context().add_class("cc-card-title")
        self._media_title_lbl = Gtk.Label(label="Nothing playing", xalign=0.0)
        self._media_title_lbl.get_style_context().add_class("cc-title")
        self._media_title_lbl.set_max_width_chars(18)
        self._media_title_lbl.set_ellipsize(3)
        self._media_artist_lbl = Gtk.Label(label="MPRIS2 ready", xalign=0.0)
        self._media_artist_lbl.get_style_context().add_class("cc-sub")
        self._media_artist_lbl.set_max_width_chars(20)
        self._media_artist_lbl.set_ellipsize(3)
        m_info.pack_start(self._media_player_lbl, False, False, 0)
        m_info.pack_start(self._media_title_lbl, False, False, 0)
        m_info.pack_start(self._media_artist_lbl, False, False, 0)

        m_ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for glyph, act in (("⏮", "prev"), ("⏯", "play"), ("⏭", "next")):
            mb = Gtk.Button(label=glyph)
            mb.get_style_context().add_class("cc-pill-btn")
            mb.get_style_context().add_class("small")
            mb.connect("clicked", lambda _b, a=act: self._media_action(a))
            m_ctrl.pack_start(mb, False, False, 0)
        m_info.pack_start(m_ctrl, False, False, 2)
        media_card.pack_start(m_info, True, True, 0)
        left.pack_start(media_card, False, False, 0)

        # System & Clock Card (real CPU / RAM / Disk / Temp / Battery ETA)
        sys_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        sys_card.get_style_context().add_class("cc-panel")
        sys_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._clock_lbl = Gtk.Label(label="--:--", xalign=0.0)
        self._clock_lbl.get_style_context().add_class("cc-clock")
        self._temp_lbl = Gtk.Label(label="--°C", xalign=1.0)
        self._temp_lbl.get_style_context().add_class("cc-temp")
        sys_top.pack_start(self._clock_lbl, True, True, 0)
        sys_top.pack_end(self._temp_lbl, False, False, 0)
        sys_card.pack_start(sys_top, False, False, 0)

        self._date_lbl = Gtk.Label(label="", xalign=0.0)
        self._date_lbl.get_style_context().add_class("cc-sub")
        sys_card.pack_start(self._date_lbl, False, False, 0)

        self._sys_metrics_lbl = Gtk.Label(label="CPU --%  ·  RAM --%  ·  Disk --%", xalign=0.0)
        self._sys_metrics_lbl.get_style_context().add_class("cc-muted")
        sys_card.pack_start(self._sys_metrics_lbl, False, False, 0)

        sys_bot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._bat_detail_lbl = Gtk.Label(label="Battery --%", xalign=0.0)
        self._bat_detail_lbl.get_style_context().add_class("cc-sub")
        ref_btn = Gtk.Button(label="↻")
        ref_btn.set_tooltip_text("Refresh status")
        ref_btn.get_style_context().add_class("cc-pill-btn")
        ref_btn.get_style_context().add_class("small")
        ref_btn.connect("clicked", lambda *_: self.refresh_async())
        sys_bot.pack_start(self._bat_detail_lbl, True, True, 0)
        sys_bot.pack_end(ref_btn, False, False, 0)
        sys_card.pack_start(sys_bot, False, False, 0)
        left.pack_start(sys_card, True, True, 0)

        # Power Actions Card (Lock, Sleep, Restart, Power Off)
        pwr_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        pwr_card.get_style_context().add_class("cc-panel")
        pwr_card.set_halign(Gtk.Align.FILL)
        for icon_name, tip, action, danger in (
            ("system-lock-screen-symbolic", "Lock Screen", "lock", False),
            ("weather-clear-night-symbolic", "Suspend / Sleep", "sleep", False),
            ("system-reboot-symbolic", "Restart", "reboot", False),
            ("system-shutdown-symbolic", "Power Off", "poweroff", True),
        ):
            pb = Gtk.Button()
            pb.set_image(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON))
            pb.set_always_show_image(True)
            pb.set_tooltip_text(tip)
            pb.get_style_context().add_class("cc-orb")
            if danger:
                pb.get_style_context().add_class("danger")
            pb.connect("clicked", lambda _b, a=action: self._power_action(a))
            pwr_card.pack_start(pb, True, False, 0)
        left.pack_start(pwr_card, False, False, 0)

        # --- RIGHT COLUMN ---
        # Quick Toggles (6 circular warm-amber buttons) + Thick Sliders Card
        qc_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        qc_card.get_style_context().add_class("cc-panel")

        orb_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        orb_row.set_homogeneous(True)
        self._btn_wifi = self._make_orb(orb_row, "network-wireless-symbolic", "Wi-Fi", self._on_wifi_toggle)
        self._btn_bt = self._make_orb(orb_row, "bluetooth-active-symbolic", "BT", self._on_bt_toggle)
        self._btn_sound = self._make_orb(orb_row, "audio-volume-high-symbolic", "Sound", self._on_mute_toggle)
        self._btn_dnd = self._make_orb(orb_row, "notifications-disabled-symbolic", "DND", self._on_dnd_toggle)
        self._btn_night = self._make_orb(orb_row, "weather-clear-night-symbolic", "Night", self._on_night_toggle)
        self._btn_air = self._make_orb(orb_row, "airplane-mode-symbolic", "Air", self._on_airplane_toggle)
        qc_card.pack_start(orb_row, False, False, 0)

        # Thick amber Volume slider
        v_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        v_ico = Gtk.Button()
        v_ico.set_image(Gtk.Image.new_from_icon_name("audio-volume-high-symbolic", Gtk.IconSize.BUTTON))
        v_ico.set_always_show_image(True)
        v_ico.get_style_context().add_class("cc-icon-btn")
        v_ico.connect("clicked", lambda *_: self._on_mute_toggle())
        self._vol_ico_btn = v_ico
        self._vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self._vol_scale.set_draw_value(False)
        self._vol_scale.get_style_context().add_class("cc-slider")
        self._vol_scale.connect("value-changed", self._on_vol_changed)
        self._vol_lbl = Gtk.Label(label="0%", width_chars=5, xalign=1.0)
        self._vol_lbl.get_style_context().add_class("cc-sub")
        v_row.pack_start(v_ico, False, False, 0)
        v_row.pack_start(self._vol_scale, True, True, 0)
        v_row.pack_end(self._vol_lbl, False, False, 0)
        qc_card.pack_start(v_row, False, False, 0)

        # Thick amber Brightness slider
        b_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        b_ico = Gtk.Image.new_from_icon_name("display-brightness-symbolic", Gtk.IconSize.BUTTON)
        b_ico.set_size_request(28, -1)
        self._bright_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 15, 100, 1)
        self._bright_scale.set_draw_value(False)
        self._bright_scale.get_style_context().add_class("cc-slider")
        self._bright_scale.connect("value-changed", self._on_bright_changed)
        self._bright_lbl = Gtk.Label(label="100%", width_chars=5, xalign=1.0)
        self._bright_lbl.get_style_context().add_class("cc-sub")
        b_row.pack_start(b_ico, False, False, 0)
        b_row.pack_start(self._bright_scale, True, True, 0)
        b_row.pack_end(self._bright_lbl, False, False, 0)
        qc_card.pack_start(b_row, False, False, 0)

        # Windows-style detail connection switcher pills
        tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._tab_btns: Dict[str, Gtk.Button] = {}
        for lbl, mode in (("Wi-Fi ▾", "wifi"), ("Bluetooth ▾", "bt"), ("Audio ▾", "audio"), ("Notifications", "notifs")):
            tb = Gtk.Button(label=lbl)
            tb.get_style_context().add_class("cc-pill-btn")
            tb.get_style_context().add_class("small")
            tb.connect("clicked", lambda _b, m=mode: self._set_drawer(m))
            self._tab_btns[mode] = tb
            tabs.pack_start(tb, True, True, 0)
        qc_card.pack_start(tabs, False, False, 0)
        right.pack_start(qc_card, False, False, 0)

        # Detailed Connections / Notifications Card
        drawer_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        drawer_card.get_style_context().add_class("cc-panel")

        dh = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._drawer_title = Gtk.Label(label="NOTIFICATIONS", xalign=0.0)
        self._drawer_title.get_style_context().add_class("cc-card-title")
        dh.pack_start(self._drawer_title, True, True, 0)

        self._drawer_action_btn = Gtk.Button(label="Settings")
        self._drawer_action_btn.get_style_context().add_class("cc-pill-btn")
        self._drawer_action_btn.get_style_context().add_class("small")
        self._drawer_action_btn.connect("clicked", self._on_drawer_action)
        dh.pack_end(self._drawer_action_btn, False, False, 0)
        drawer_card.pack_start(dh, False, False, 0)

        self._drawer_scroll = Gtk.ScrolledWindow()
        self._drawer_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._drawer_scroll.set_min_content_height(155)
        self._drawer_scroll.set_max_content_height(185)
        self._drawer_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._drawer_scroll.add(self._drawer_box)
        drawer_card.pack_start(self._drawer_scroll, True, True, 0)

        df = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sbtn = Gtk.Button(label="⚙ KaliOS Settings")
        sbtn.get_style_context().add_class("cc-pill-btn")
        sbtn.get_style_context().add_class("small")
        sbtn.connect("clicked", lambda *_: self._launch_and_hide([sys.executable, "-m", "settings_app.main"], cwd=str(PROJECT_ROOT)))
        clr_btn = Gtk.Button(label="Clear all")
        clr_btn.get_style_context().add_class("cc-pill-btn")
        clr_btn.get_style_context().add_class("small")
        clr_btn.connect("clicked", lambda *_: (self.notifs.clear(), self._set_drawer("notifs")))
        df.pack_start(sbtn, False, False, 0)
        df.pack_end(clr_btn, False, False, 0)
        drawer_card.pack_start(df, False, False, 0)

        right.pack_start(drawer_card, True, True, 0)
        self._tick_clock()
        self._set_drawer("notifs")

    def _make_orb(self, parent: Gtk.Box, icon_name: str, label: str, cb) -> Gtk.Button:
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        btn = Gtk.Button()
        btn.set_image(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON))
        btn.set_always_show_image(True)
        btn.get_style_context().add_class("cc-orb")
        btn.set_halign(Gtk.Align.CENTER)
        btn.connect("clicked", lambda *_: cb())
        lbl = Gtk.Label(label=label)
        lbl.get_style_context().add_class("cc-orb-lbl")
        wrap.pack_start(btn, False, False, 0)
        wrap.pack_start(lbl, False, False, 0)
        parent.pack_start(wrap, True, True, 0)
        return btn

    def _set_orb_active(self, btn: Gtk.Button, active: bool) -> None:
        ctx = btn.get_style_context()
        if active:
            ctx.add_class("active")
        else:
            ctx.remove_class("active")

    # ---------------- State Refresh ----------------

    def _tick_clock(self) -> bool:
        if not self.get_visible():
            return True
        now = datetime.now()
        key = now.strftime("%Y-%m-%d %H:%M")
        if key == self._last_clock_str:
            return True
        self._last_clock_str = key
        self._clock_lbl.set_text(now.strftime("%-I:%M"))
        self._date_lbl.set_text(now.strftime("%A, %B %-d"))
        self._tb_clock.set_text(now.strftime("%-I:%M  %a, %-d %b"))
        return True

    def refresh_async(self) -> None:
        def _work() -> None:
            # Ensure >=0.18s delta between CPU baseline read and first display sample.
            elapsed = time.monotonic() - self._first_cpu_prime_ts
            if elapsed < 0.18:
                time.sleep(0.18 - elapsed)
            wifi_on = self.wifi.is_enabled()
            ssid = self.wifi.current_ssid() if wifi_on else ""
            bt_on = self.bt.is_powered()
            air_on = is_airplane_mode()
            dnd_on = _is_dnd_enabled()
            aud = self.audio.read()
            bri = self.bright.read()
            bat = self.bat.read()
            sys_s = self.sys_mon.read()
            med = self.media.read()
            GLib.idle_add(self._apply_state, wifi_on, ssid, bt_on, air_on, dnd_on, aud, bri, bat, sys_s, med)

        threading.Thread(target=_work, daemon=True).start()

    def _apply_state(self, wifi_on, ssid, bt_on, air_on, dnd_on, aud, bri, bat, sys_s, med) -> bool:
        self._wifi_on = wifi_on
        self._wifi_ssid = ssid
        self._bt_on = bt_on
        self._air_on = air_on
        self._dnd_on = dnd_on
        self._audio_muted = aud.muted
        self._audio_vol = aud.volume_percent

        self._set_orb_active(self._btn_wifi, wifi_on)
        self._set_orb_active(self._btn_bt, bt_on)
        self._set_orb_active(self._btn_sound, aud.available and not aud.muted)
        self._set_orb_active(self._btn_dnd, dnd_on)
        self._set_orb_active(self._btn_night, self.night.enabled)
        self._set_orb_active(self._btn_air, air_on)

        self._tb_wifi.set_text(f"📶 {ssid[:14]}" if ssid else ("📶 On" if wifi_on else "📶 Off"))
        self._tb_bt.set_text("ᛒ On" if bt_on else "ᛒ Off")
        self._tb_audio.set_text("🔇 Mute" if aud.muted else (f"🔊 {aud.volume_percent}%" if aud.available else "🔊 N/A"))
        if bat.present:
            bolt = "⚡" if bat.charging else "🔋"
            self._tb_bat.set_text(f"{bolt} {bat.percent:.0f}%")
            eta = f" · {bat.time_remaining_str}" if bat.time_remaining_str else ""
            self._bat_detail_lbl.set_text(f"{bat.percent:.0f}% · {bat.status}{eta}")
        else:
            self._tb_bat.set_text("🔌 AC")
            self._bat_detail_lbl.set_text("AC Power")

        self._sys_metrics_lbl.set_text(
            f"CPU {sys_s.cpu_percent:.0f}%  ·  RAM {sys_s.ram_percent:.0f}%  ·  Disk {sys_s.disk_percent:.0f}%"
        )
        self._temp_lbl.set_text(f"{sys_s.cpu_temp_c:.0f}°C" if sys_s.cpu_temp_c is not None else "--°C")

        if med.available:
            self._media_player_lbl.set_text(med.player_name.upper())
            self._media_title_lbl.set_text(med.title or "Unknown Title")
            self._media_artist_lbl.set_text(med.artist or med.status)
            self._update_media_art(med.art_url)
        else:
            self._media_player_lbl.set_text("MEDIA")
            self._media_title_lbl.set_text("Nothing playing")
            self._media_artist_lbl.set_text("MPRIS2 ready")
            self._update_media_art("")

        self._updating_sliders = True
        self._vol_scale.set_value(0 if aud.muted else min(100, aud.volume_percent))
        self._vol_lbl.set_text("Mute" if aud.muted else (f"{aud.volume_percent}%" if aud.available else "N/A"))
        ico_name = "audio-volume-muted-symbolic" if aud.muted else "audio-volume-high-symbolic"
        self._vol_ico_btn.set_image(Gtk.Image.new_from_icon_name(ico_name, Gtk.IconSize.BUTTON))
        self._btn_sound.set_image(Gtk.Image.new_from_icon_name(ico_name, Gtk.IconSize.BUTTON))
        self._bright_scale.set_value(bri.percent)
        self._bright_lbl.set_text(f"{bri.percent}%" if bri.available else "N/A")
        self._updating_sliders = False
        return False

    # ---------------- Detailed Connections & Notifications Drawer ----------------

    def _set_drawer(self, mode: str, rescan: bool = False) -> None:
        self._drawer_mode = mode
        for k, tb in self._tab_btns.items():
            ctx = tb.get_style_context()
            ctx.add_class("active") if k == mode else ctx.remove_class("active")

        for child in self._drawer_box.get_children():
            self._drawer_box.remove(child)

        if mode == "wifi":
            self._drawer_title.set_text("WI-FI NETWORKS")
            self._drawer_action_btn.set_label("Rescan")
            self._drawer_box.pack_start(Gtk.Label(label="Loading networks…", xalign=0.0), False, False, 2)
            self._drawer_box.show_all()
            threading.Thread(target=self._populate_wifi_async, args=(rescan,), daemon=True).start()
        elif mode == "bt":
            self._drawer_title.set_text("BLUETOOTH DEVICES")
            self._drawer_action_btn.set_label("Manager")
            self._drawer_box.pack_start(Gtk.Label(label="Loading devices…", xalign=0.0), False, False, 2)
            self._drawer_box.show_all()
            threading.Thread(target=self._populate_bt_async, daemon=True).start()
        elif mode == "audio":
            self._drawer_title.set_text("AUDIO OUTPUT DEVICES")
            self._drawer_action_btn.set_label("Mixer")
            self._drawer_box.pack_start(Gtk.Label(label="Loading sinks…", xalign=0.0), False, False, 2)
            self._drawer_box.show_all()
            threading.Thread(target=self._populate_audio_async, daemon=True).start()
        else:
            self._drawer_title.set_text("NOTIFICATIONS")
            self._drawer_action_btn.set_label("Settings")
            self._populate_notifs()

    def _on_drawer_action(self, *_args) -> None:
        if self._drawer_mode == "wifi":
            self._set_drawer("wifi", rescan=True)
        elif self._drawer_mode == "bt":
            self._launch_and_hide(["blueman-manager"])
        elif self._drawer_mode == "audio":
            self._launch_and_hide(["pavucontrol"])
        else:
            self._launch_and_hide([sys.executable, "-m", "settings_app.main"], cwd=str(PROJECT_ROOT))

    def _clear_drawer_box(self) -> None:
        for child in self._drawer_box.get_children():
            self._drawer_box.remove(child)

    def _populate_wifi_async(self, rescan: bool) -> None:
        nets = self.wifi.list_networks(rescan=rescan)
        GLib.idle_add(self._render_wifi, nets)

    def _render_wifi(self, nets) -> bool:
        if self._drawer_mode != "wifi":
            return False
        self._clear_drawer_box()
        if not nets:
            lbl = Gtk.Label(label="No Wi-Fi networks found" if self._wifi_on else "Wi-Fi is turned off", xalign=0.0)
            lbl.get_style_context().add_class("cc-sub")
            self._drawer_box.pack_start(lbl, False, False, 4)
        for n in nets[:12]:
            row = Gtk.Button()
            row.get_style_context().add_class("cc-row-btn")
            if n.active:
                row.get_style_context().add_class("connected")
            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            left = Gtk.Label(label=f"{'✓ ' if n.active else ''}{n.ssid}", xalign=0.0)
            left.set_ellipsize(3)
            right = Gtk.Label(label=f"{n.signal}% · {n.security}" if not n.active else "Connected", xalign=1.0)
            right.get_style_context().add_class("cc-muted")
            inner.pack_start(left, True, True, 0)
            inner.pack_end(right, False, False, 0)
            row.add(inner)
            row.connect(
                "clicked",
                lambda _b, net=n: threading.Thread(
                    target=lambda: (
                        self.wifi.disconnect_active() if net.active else self.wifi.connect(net.ssid),
                        self.refresh_async(),
                        GLib.idle_add(self._set_drawer, "wifi", False),
                    ),
                    daemon=True,
                ).start(),
            )
            self._drawer_box.pack_start(row, False, False, 0)
        self._drawer_box.show_all()
        return False

    def _populate_bt_async(self) -> None:
        devs = self.bt.list_devices()
        GLib.idle_add(self._render_bt, devs)

    def _render_bt(self, devs) -> bool:
        if self._drawer_mode != "bt":
            return False
        self._clear_drawer_box()
        if not devs:
            lbl = Gtk.Label(label="No paired Bluetooth devices. Click Manager to pair.", xalign=0.0)
            lbl.set_line_wrap(True)
            lbl.get_style_context().add_class("cc-sub")
            self._drawer_box.pack_start(lbl, False, False, 4)
        for d in devs[:12]:
            row = Gtk.Button()
            row.get_style_context().add_class("cc-row-btn")
            if d.connected:
                row.get_style_context().add_class("connected")
            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            inner.pack_start(Gtk.Label(label=f"{'✓ ' if d.connected else ''}{d.name}", xalign=0.0), True, True, 0)
            st = Gtk.Label(label="Connected" if d.connected else "Paired", xalign=1.0)
            st.get_style_context().add_class("cc-muted")
            inner.pack_end(st, False, False, 0)
            row.add(inner)
            row.connect(
                "clicked",
                lambda _b, dev=d: threading.Thread(
                    target=lambda: (
                        self.bt.disconnect(dev.mac) if dev.connected else self.bt.connect(dev.mac),
                        self.refresh_async(),
                        GLib.idle_add(self._set_drawer, "bt", False),
                    ),
                    daemon=True,
                ).start(),
            )
            self._drawer_box.pack_start(row, False, False, 0)
        self._drawer_box.show_all()
        return False

    def _populate_audio_async(self) -> None:
        sinks = _list_audio_sinks()
        GLib.idle_add(self._render_audio, sinks)

    def _render_audio(self, sinks) -> bool:
        if self._drawer_mode != "audio":
            return False
        self._clear_drawer_box()
        if not sinks:
            lbl = Gtk.Label(label="No audio output devices reported.", xalign=0.0)
            lbl.get_style_context().add_class("cc-sub")
            self._drawer_box.pack_start(lbl, False, False, 4)
        for name, desc, active in sinks:
            row = Gtk.Button()
            row.get_style_context().add_class("cc-row-btn")
            if active:
                row.get_style_context().add_class("connected")
            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            dl = Gtk.Label(label=f"{'✓ ' if active else ''}{desc}", xalign=0.0)
            dl.set_ellipsize(3)
            inner.pack_start(dl, True, True, 0)
            st = Gtk.Label(label="Active" if active else "Use", xalign=1.0)
            st.get_style_context().add_class("cc-muted")
            inner.pack_end(st, False, False, 0)
            row.add(inner)
            row.connect(
                "clicked",
                lambda _b, sname=name: threading.Thread(
                    target=lambda: (_set_default_sink(sname), self.refresh_async(), GLib.idle_add(self._set_drawer, "audio", False)),
                    daemon=True,
                ).start(),
            )
            self._drawer_box.pack_start(row, False, False, 0)
        self._drawer_box.show_all()
        return False

    def _populate_notifs(self) -> None:
        self._clear_drawer_box()
        status_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        status_card.get_style_context().add_class("cc-row-card")
        dnd_txt = "Do Not Disturb is ON" if self._dnd_on else "Notifications active"
        daemon_txt = "xfce4-notifyd running" if self.notifs.daemon_running() else "Daemon offline"
        t = Gtk.Label(label=dnd_txt, xalign=0.0)
        t.get_style_context().add_class("cc-title")
        s = Gtk.Label(label=daemon_txt, xalign=0.0)
        s.get_style_context().add_class("cc-muted")
        status_card.pack_start(t, False, False, 0)
        status_card.pack_start(s, False, False, 0)
        self._drawer_box.pack_start(status_card, False, False, 0)

        items = self.notifs.list_items()
        if not items:
            empty = Gtk.Label(label="No recent notifications in cache.\nUse Wi-Fi ▾, Bluetooth ▾, or Audio ▾ above for live connections.", xalign=0.0)
            empty.set_line_wrap(True)
            empty.get_style_context().add_class("cc-sub")
            self._drawer_box.pack_start(empty, False, False, 4)
        else:
            for it in items:
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                card.get_style_context().add_class("cc-row-card")
                hl = Gtk.Label(label=f"{it.title}  ·  {it.timestamp}", xalign=0.0)
                hl.get_style_context().add_class("cc-title")
                bl = Gtk.Label(label=it.body, xalign=0.0)
                bl.set_line_wrap(True)
                bl.get_style_context().add_class("cc-sub")
                card.pack_start(hl, False, False, 0)
                if it.body:
                    card.pack_start(bl, False, False, 0)
                self._drawer_box.pack_start(card, False, False, 0)
        self._drawer_box.show_all()

    # ---------------- Interactive Actions ----------------

    def _on_wifi_toggle(self) -> None:
        threading.Thread(target=lambda: (self.wifi.toggle(), time.sleep(0.35), self.refresh_async()), daemon=True).start()

    def _on_bt_toggle(self) -> None:
        threading.Thread(target=lambda: (self.bt.toggle(), time.sleep(0.35), self.refresh_async()), daemon=True).start()

    def _on_mute_toggle(self) -> None:
        threading.Thread(target=lambda: (self.audio.toggle_mute(), time.sleep(0.1), self.refresh_async()), daemon=True).start()

    def _on_dnd_toggle(self) -> None:
        nxt = not self._dnd_on
        self._dnd_on = nxt
        self._set_orb_active(self._btn_dnd, nxt)
        threading.Thread(target=lambda: (_set_dnd_enabled(nxt), self.refresh_async()), daemon=True).start()

    def _on_airplane_toggle(self) -> None:
        threading.Thread(target=lambda: (set_airplane_mode(not is_airplane_mode()), self.refresh_async()), daemon=True).start()

    def _on_night_toggle(self) -> None:
        self.night.toggle()
        self.refresh_async()

    def _on_bright_changed(self, scale: Gtk.Scale) -> None:
        if self._updating_sliders:
            return
        pct = int(round(scale.get_value()))
        self._bright_lbl.set_text(f"{pct}%")
        with self._bri_lock:
            self._pending_bri = pct
            if self._bri_worker_active:
                return
            self._bri_worker_active = True

        def _worker() -> None:
            while True:
                with self._bri_lock:
                    target = self._pending_bri
                    self._pending_bri = None
                    if target is None:
                        self._bri_worker_active = False
                        return
                self.bright.set_percent(target)
                time.sleep(0.03)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_vol_changed(self, scale: Gtk.Scale) -> None:
        if self._updating_sliders:
            return
        pct = int(round(scale.get_value()))
        self._vol_lbl.set_text(f"{pct}%")
        self._tb_audio.set_text(f"🔊 {pct}%")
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
                self.audio.set_volume(target, unmute=True)
                time.sleep(0.03)

        threading.Thread(target=_worker, daemon=True).start()

    def _media_action(self, act: str) -> None:
        def _run() -> None:
            if act == "play":
                self.media.play_pause()
            elif act == "next":
                self.media.next_track()
            elif act == "prev":
                self.media.previous_track()
            time.sleep(0.18)
            self.refresh_async()

        threading.Thread(target=_run, daemon=True).start()

    def _power_action(self, action: str) -> None:
        if action == "lock":
            self._launch_and_hide(["xflock4"])
            return
        if action == "sleep":
            self.hide()
            if shutil.which("systemctl"):
                spawn_detached(["systemctl", "suspend"])
            return
        if action in ("reboot", "poweroff"):
            # Safe native XFCE confirmation dialog (never shuts down accidentally!).
            self.hide()
            if shutil.which("xfce4-session-logout"):
                flag = "--reboot" if action == "reboot" else "--halt"
                spawn_detached(["xfce4-session-logout", flag])
            return

    def _launch_and_hide(self, cmd: List[str], cwd: Optional[str] = None) -> None:
        if not cmd or not shutil.which(cmd[0]):
            return
        self.hide()
        spawn_detached(cmd, cwd=cwd)

    def _apply_accent_css(self) -> None:
        mode = str(self.cfg.get("control_center", "accent_mode", "amber")).lower()
        if mode == "wallpaper":
            acc = str(self.cfg.get("appearance", "accent_color", "#5B9BFF"))
            fg = "#FFFFFF"
        else:
            acc = "#F5A14B"
            fg = "#1A140D"
        css_txt = (
            f".cc-orb.active {{ background-color: {acc}; color: {fg}; }}\n"
            f".cc-orb.active image {{ color: {fg}; }}\n"
            f".cc-pill-btn.active {{ background-color: {acc}; color: {fg}; }}\n"
            f"scale.cc-slider highlight {{ background-color: {acc}; }}\n"
        )
        try:
            self._accent_css.load_from_data(css_txt.encode("utf-8"))
        except Exception:
            pass

    def _toggle_accent_mode(self, *_args) -> None:
        cur = str(self.cfg.get("control_center", "accent_mode", "amber")).lower()
        nxt = "wallpaper" if cur == "amber" else "amber"
        self.cfg.set("control_center", "accent_mode", nxt, autosave=True)
        self._apply_accent_css()

    def _update_media_art(self, art_url: str) -> None:
        """Render strictly local file:// MPRIS album art; never perform remote HTTP fetches."""
        if art_url == self._last_art_url:
            return
        self._last_art_url = art_url
        for ch in self._media_art_box.get_children():
            self._media_art_box.remove(ch)
        loaded = False
        if art_url and art_url.startswith("file://"):
            from urllib.parse import unquote
            fp = Path(unquote(art_url[7:]))
            if fp.is_file():
                try:
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(fp), 44, 44, True)
                    self._media_art_box.pack_start(Gtk.Image.new_from_pixbuf(pb), True, True, 0)
                    loaded = True
                except Exception:
                    loaded = False
        if not loaded:
            note = Gtk.Label(label="♪")
            note.set_markup("<span size='x-large' foreground='#FFFFFF'>♪</span>")
            self._media_art_box.pack_start(note, True, True, 0)
        self._media_art_box.show_all()

    def _on_key(self, _w, ev) -> bool:
        if ev.keyval == Gdk.KEY_Escape:
            self.hide()
            return True
        return False

    def _on_focus_out(self, _w, _ev) -> bool:
        if not self._dialog_open and self.get_visible() and (time.monotonic() - self._shown_at) > 0.7:
            GLib.timeout_add(160, self._maybe_hide_unfocused)
        return False

    def _maybe_hide_unfocused(self) -> bool:
        if not self.is_active() and not self._dialog_open and (time.monotonic() - self._shown_at) > 0.7:
            self.hide()
        return False


class _CCIPC:
    def __init__(self, path: Path, win: ControlCenterWindow) -> None:
        self.path = path
        self.win = win
        self._running = True
        self._sock: socket.socket | None = None

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        if self.path.exists():
            self.path.unlink()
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
                    raw = conn.recv(2048).decode("utf-8", errors="ignore").strip()
                    cmd = json.loads(raw) if raw else {}
                    act = str(cmd.get("action", "")).lower()
                    if act == "toggle":
                        GLib.idle_add(self._toggle)
                        resp = {"ok": True}
                    elif act == "show":
                        GLib.idle_add(self._show)
                        resp = {"ok": True}
                    elif act == "hide":
                        GLib.idle_add(self.win.hide)
                        resp = {"ok": True}
                    elif act == "reload":
                        self.win.cfg.load()
                        GLib.idle_add(self.win._reposition)
                        resp = {"ok": True}
                    elif act == "status":
                        resp = {"ok": True, "visible": bool(self.win.get_visible())}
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

    def _show(self) -> bool:
        self.win._shown_at = time.monotonic()
        self.win._last_clock_str = ""
        self.win.refresh_async()
        self.win._reposition()
        self.win.show_all()
        self.win._tick_clock()
        self.win.present()
        return False

    def _toggle(self) -> bool:
        if self.win.get_visible():
            self.win.hide()
        else:
            self._show()
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="KaliOS Sonoma Control Center")
    parser.add_argument("--show", action="store_true", help="Show immediately on launch")
    args = parser.parse_args()
    if not os.environ.get("DISPLAY"):
        return 1
    if is_running("control_center", exclude_self=True):
        return 0
    write_pid("control_center")
    cfg = ConfigManager()
    win = ControlCenterWindow(cfg)
    ipc = _CCIPC(CONTROL_CENTER_SOCKET_PATH, win)
    ipc.start()
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(Gtk.main_quit))
    if args.show:
        win._shown_at = time.monotonic()
        win.refresh_async()
        win.show_all()
        win._tick_clock()
        win.present()
    # In on-demand mode, gracefully reclaim ~85 MB RAM after 180s continuously hidden.
    idle_limit_s = int(cfg.get("system", "overlay_idle_exit_s", 180))
    if idle_limit_s > 0 and not bool(cfg.get("system", "preload_overlays", False)):
        hidden_since = [None]

        def _idle_reap() -> bool:
            if win.get_visible():
                hidden_since[0] = None
            elif hidden_since[0] is None:
                hidden_since[0] = time.monotonic()
            elif (time.monotonic() - hidden_since[0]) >= idle_limit_s:
                Gtk.main_quit()
                return False
            return True

        GLib.timeout_add_seconds(15, _idle_reap)
    try:
        Gtk.main()
    finally:
        ipc.stop()
        remove_pid("control_center")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
