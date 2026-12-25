"""Modern dark glassmorphism KaliOS Sonoma Settings application (GTK 3.0)."""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from compositor.compatibility import (
    GENERATED_PICOM_CONF,
    PROFILES,
    USER_PICOM_CONF,
    apply_profile_to_config,
    detect_picom_capabilities,
    generate_picom_config,
    restart_picom,
)
from core import PROJECT_ROOT
from core.autostart_manager import disable_autostart, enable_autostart, is_autostart_enabled
from core.config_manager import ConfigManager
from core.ipc import broadcast_settings_reload, detect_restart_required_changes
from core.logging_config import configure_logging
from core.panel_sync import DOCK_IPC_SOCKET_PATH, send_socket_cmd
from core.process_manager import send_ipc, spawn_detached
from core.system_detector import detect_system
from core.theme_manager import (
    apply_appearance,
    ensure_default_wallpaper,
    list_installed_gtk_themes,
    list_installed_icon_themes,
)
from dock.plank_manager import apply_plank_settings

logger = logging.getLogger("kalios.settings")


class KaliOSSettingsWindow(Gtk.Window):
    """Unified Settings window covering Appearance, Dynamic Island, Effects, Top Bar, Dock, System."""

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(title="KaliOS Sonoma Settings")
        self.cfg = config_mgr
        self._widgets: Dict[tuple[str, str], Callable[[], Any]] = {}
        self._widget_refs: Dict[tuple[str, str], Gtk.Widget] = {}
        self.set_default_size(820, 560)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_wmclass("kalios-settings", "KaliOS-Settings")
        self._apply_css()
        self._build_ui()

    def _apply_css(self) -> None:
        css_path = PROJECT_ROOT / "themes" / "gtk" / "kalios-sonoma.css"
        css = Gtk.CssProvider()
        if css_path.is_file():
            css.load_from_path(str(css_path))
        else:
            css.load_from_data(b"window { background-color: #14161D; color: #F5F7FA; }")
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        # Prefer dark theme variant inside Settings app.
        settings = Gtk.Settings.get_default()
        if settings:
            settings.set_property("gtk-application-prefer-dark-theme", True)

    def _build_ui(self) -> None:
        # Modern headerbar
        hb = Gtk.HeaderBar()
        hb.set_show_close_button(True)
        hb.set_title("KaliOS Sonoma Settings")
        hb.set_subtitle("Desktop Environment Preferences")
        self.set_titlebar(hb)

        apply_btn = Gtk.Button(label="Save & Apply")
        apply_btn.get_style_context().add_class("suggested-action")
        apply_btn.connect("clicked", self._on_save_apply)
        hb.pack_end(apply_btn)

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add(root)

        # Left sidebar
        sidebar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        sidebar_box.get_style_context().add_class("kalios-sidebar")
        sidebar_box.set_size_request(210, -1)

        stack = Gtk.Stack()
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.set_transition_duration(180)

        sidebar = Gtk.StackSidebar()
        sidebar.set_stack(stack)
        sidebar_box.pack_start(sidebar, True, True, 0)

        root.pack_start(sidebar_box, False, False, 0)
        root.pack_start(stack, True, True, 0)

        # Pages
        pages = [
            ("appearance", "Appearance", self._page_appearance()),
            ("island", "Dynamic Island", self._page_island()),
            ("gestures", "Gestures & Nav", self._page_gestures()),
            ("taskview", "Task View", self._page_task_view()),
            ("control", "Control Center", self._page_control_center()),
            ("effects", "Effects & Picom", self._page_effects()),
            ("topbar", "Top Menu Bar", self._page_topbar()),
            ("dock", "Dock (Plank)", self._page_dock()),
            ("system", "System & Recovery", self._page_system()),
        ]
        for name, title, widget in pages:
            sc = Gtk.ScrolledWindow()
            sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            sc.add(widget)
            stack.add_titled(sc, name, title)

        # Status toast label pinned bottom of sidebar
        self._status_lbl = Gtk.Label(label="Ready")
        self._status_lbl.set_margin_start(12)
        self._status_lbl.set_margin_end(12)
        self._status_lbl.set_margin_bottom(12)
        self._status_lbl.set_xalign(0.0)
        self._status_lbl.get_style_context().add_class("kalios-muted")
        sidebar_box.pack_end(self._status_lbl, False, False, 0)

    # ---------------- Helper Row Builders ----------------

    @staticmethod
    def _new_page(heading: str, subtitle: str) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(28)
        box.set_margin_end(28)

        h = Gtk.Label(label=heading, xalign=0.0)
        h.get_style_context().add_class("kalios-heading")
        s = Gtk.Label(label=subtitle, xalign=0.0)
        s.get_style_context().add_class("kalios-muted")
        box.pack_start(h, False, False, 0)
        box.pack_start(s, False, False, 0)
        return box

    @staticmethod
    def _card() -> Gtk.Box:
        c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        c.get_style_context().add_class("kalios-card")
        return c

    def _add_row(self, card: Gtk.Box, label: str, control: Gtk.Widget, desc: str = "") -> None:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        lbl = Gtk.Label(label=label, xalign=0.0)
        left.pack_start(lbl, False, False, 0)
        if desc:
            d = Gtk.Label(label=desc, xalign=0.0)
            d.get_style_context().add_class("kalios-muted")
            left.pack_start(d, False, False, 0)
        row.pack_start(left, True, True, 0)
        control.set_valign(Gtk.Align.CENTER)
        row.pack_end(control, False, False, 0)
        card.pack_start(row, False, False, 0)

    def _switch(self, section: str, key: str) -> Gtk.Switch:
        sw = Gtk.Switch()
        sw.set_active(bool(self.cfg.get(section, key, False)))
        self._widgets[(section, key)] = sw.get_active
        self._widget_refs[(section, key)] = sw
        return sw

    def _spin_int(self, section: str, key: str, lo: int, hi: int, step: int = 1) -> Gtk.SpinButton:
        sb = Gtk.SpinButton.new_with_range(lo, hi, step)
        sb.set_value(int(self.cfg.get(section, key, lo)))
        self._widgets[(section, key)] = lambda: int(sb.get_value())
        self._widget_refs[(section, key)] = sb
        return sb

    def _scale_float(self, section: str, key: str, lo: float, hi: float, step: float = 0.05) -> Gtk.Scale:
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        sc.set_size_request(180, -1)
        sc.set_value(float(self.cfg.get(section, key, lo)))
        sc.set_value_pos(Gtk.PositionType.RIGHT)
        self._widgets[(section, key)] = lambda: round(float(sc.get_value()), 2)
        return sc

    def _combo(self, section: str, key: str, options: list[str]) -> Gtk.ComboBoxText:
        cb = Gtk.ComboBoxText()
        current = str(self.cfg.get(section, key, options[0] if options else ""))
        active_idx = 0
        for i, opt in enumerate(options):
            cb.append_text(opt)
            if opt == current:
                active_idx = i
        if options:
            cb.set_active(active_idx)
        self._widgets[(section, key)] = lambda: cb.get_active_text() or current
        self._widget_refs[(section, key)] = cb
        return cb

    def _entry(self, section: str, key: str, width_chars: int = 18) -> Gtk.Entry:
        en = Gtk.Entry()
        en.set_width_chars(width_chars)
        en.set_text(str(self.cfg.get(section, key, "")))
        self._widgets[(section, key)] = lambda: en.get_text().strip()
        return en

    # ---------------- Pages ----------------

    def _page_appearance(self) -> Gtk.Box:
        p = self._new_page("Appearance", "Theme, accent color, icon pack, typography, and wallpaper.")
        c = self._card()
        self._add_row(c, "Color Mode", self._combo("appearance", "mode", ["dark", "light"]), "Use dark glass or light variant")
        self._add_row(c, "Accent Color", self._entry("appearance", "accent_color", 10), "Hex color (e.g. #0A84FF)")

        gtk_themes = list_installed_gtk_themes() or ["Kali-Dark", "Adwaita-dark"]
        icon_themes = list_installed_icon_themes() or ["Flat-Remix-Blue-Dark", "Adwaita"]
        self._add_row(c, "Dark GTK Theme", self._combo("appearance", "gtk_theme_dark", list(dict.fromkeys(["WhiteSur-Dark"] + gtk_themes))))
        self._add_row(c, "Icon Theme (Dark)", self._combo("appearance", "icon_theme_dark", list(dict.fromkeys(["WhiteSur-dark"] + icon_themes))))
        self._add_row(c, "UI Font Family", self._entry("appearance", "font_family", 14), "Default: Inter")
        self._add_row(c, "Font Size", self._spin_int("appearance", "font_size", 8, 16, 1))

        wp_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        wp_entry = self._entry("appearance", "wallpaper_path", 18)
        wp_btn = Gtk.Button(label="Browse…")
        wp_btn.connect("clicked", lambda *_: self._choose_wallpaper(wp_entry))
        wp_box.pack_start(wp_entry, True, True, 0)
        wp_box.pack_start(wp_btn, False, False, 0)
        self._add_row(c, "Wallpaper", wp_box, "PNG/JPG backdrop image")

        gen_btn = Gtk.Button(label="Generate Sonoma Aurora Wallpaper")
        gen_btn.connect("clicked", lambda *_: self._generate_wp(wp_entry))
        c.pack_start(gen_btn, False, False, 4)

        p.pack_start(c, False, False, 0)
        return p

    def _page_island(self) -> Gtk.Box:
        p = self._new_page("Dynamic Island", "Floating pill geometry, monitors, visibility, and animation speed.")
        c = self._card()
        self._add_row(c, "Enable Dynamic Island", self._switch("dynamic_island", "enabled"))
        self._add_row(c, "Collapsed Width (px)", self._spin_int("dynamic_island", "width", 220, 900, 10))
        self._add_row(c, "Collapsed Height (px)", self._spin_int("dynamic_island", "height", 30, 96, 2))
        self._add_row(c, "Expanded Width (px)", self._spin_int("dynamic_island", "expanded_width", 380, 1100, 10))
        self._add_row(c, "Expanded Height (px)", self._spin_int("dynamic_island", "expanded_height", 200, 720, 10))
        self._add_row(c, "Top Margin (px)", self._spin_int("dynamic_island", "top_margin", 0, 120, 2))
        self._add_row(c, "Glass Opacity", self._scale_float("dynamic_island", "opacity", 0.35, 1.0, 0.05))
        self._add_row(c, "Corner Radius (px)", self._spin_int("dynamic_island", "corner_radius", 0, 48, 1))
        self._add_row(c, "24-Hour Clock", self._switch("dynamic_island", "use_24h_clock"))
        self._add_row(c, "Show Seconds", self._switch("dynamic_island", "show_seconds"))
        self._add_row(c, "Show Date", self._switch("dynamic_island", "show_date"))
        self._add_row(c, "Show Wi-Fi Indicator", self._switch("dynamic_island", "show_wifi"))
        self._add_row(c, "Show Battery", self._switch("dynamic_island", "show_battery"))
        self._add_row(c, "Show Audio Indicator", self._switch("dynamic_island", "show_audio"))
        self._add_row(c, "Smooth Animations", self._switch("dynamic_island", "animations_enabled"))
        self._add_row(c, "Animation Speed", self._scale_float("dynamic_island", "animation_speed", 0.5, 2.5, 0.1))
        self._add_row(c, "Notifications in Pill", self._switch("dynamic_island", "notifications_enabled"))
        self._add_row(c, "Default Tab", self._combo("dynamic_island", "default_tab", ["overview", "system", "network", "media"]))
        p.pack_start(c, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for lbl, action in (
            ("Toggle Island", {"action": "toggle"}),
            ("Test Notification", {"action": "notify", "title": "KaliOS Sonoma", "body": "Live Dynamic Island preview!", "kind": "info", "progress": 0.78}),
        ):
            b = Gtk.Button(label=lbl)
            b.connect("clicked", lambda _w, a=action: send_ipc(a))
            btns.pack_start(b, False, False, 0)
        p.pack_start(btns, False, False, 0)
        return p

    def _page_gestures(self) -> Gtk.Box:
        p = self._new_page("Gestures & Navigation", "Three-finger touchpad gestures and desktop switching.")
        c = self._card()
        opts = ["show-desktop", "task-view", "next-desktop", "prev-desktop", "control-center", "none"]
        self._add_row(c, "Enable Three-Finger Gestures", self._switch("gestures", "enabled"))
        self._add_row(c, "Backend", self._combo("gestures", "backend", ["auto", "touchegg", "libinput-gestures", "evdev", "shortcuts"]))
        self._add_row(c, "Swipe Down Action", self._combo("gestures", "swipe_down", opts))
        self._add_row(c, "Swipe Up Action", self._combo("gestures", "swipe_up", opts))
        self._add_row(c, "Swipe Left Action", self._combo("gestures", "swipe_left", opts))
        self._add_row(c, "Swipe Right Action", self._combo("gestures", "swipe_right", opts))
        self._add_row(c, "Sensitivity", self._scale_float("gestures", "sensitivity", 0.4, 2.5, 0.1))
        self._add_row(c, "Threshold (px)", self._spin_int("gestures", "threshold_px", 40, 400, 10))
        self._add_row(c, "Debounce (ms)", self._spin_int("gestures", "debounce_ms", 150, 1500, 25))
        p.pack_start(c, False, False, 0)
        return p

    def _page_task_view(self) -> Gtk.Box:
        p = self._new_page("Task View", "Full-screen glassmorphic window & virtual desktop overview.")
        c = self._card()
        self._add_row(c, "Enable Task View", self._switch("task_view", "enabled"))
        self._add_row(c, "Card Width (px)", self._spin_int("task_view", "card_width", 180, 420, 10))
        self._add_row(c, "Grid Spacing (px)", self._spin_int("task_view", "grid_spacing", 8, 40, 2))
        self._add_row(c, "Preview Cache TTL (s)", self._scale_float("task_view", "preview_refresh_s", 1.0, 20.0, 1.0))
        self._add_row(c, "Background Blur", self._switch("task_view", "background_blur"))
        self._add_row(c, "Show Virtual Desktops", self._switch("task_view", "show_desktops"))
        p.pack_start(c, False, False, 0)
        return p

    def _page_control_center(self) -> Gtk.Box:
        p = self._new_page("Control Center", "Windows 11-inspired Quick Settings popup in bottom-right.")
        c = self._card()
        self._add_row(c, "Enable Control Center", self._switch("control_center", "enabled"))
        self._add_row(c, "Panel Width (px)", self._spin_int("control_center", "width", 280, 520, 10))
        self._add_row(c, "Bottom Margin (px)", self._spin_int("control_center", "bottom_margin", 0, 200, 4))
        self._add_row(c, "Right Margin (px)", self._spin_int("control_center", "right_margin", 0, 200, 4))
        self._add_row(c, "Opacity", self._scale_float("control_center", "opacity", 0.35, 1.0, 0.05))
        self._add_row(c, "Blur Intensity", self._spin_int("control_center", "blur_intensity", 0, 20, 1))
        self._add_row(c, "Show Wi-Fi", self._switch("control_center", "show_wifi"))
        self._add_row(c, "Show Bluetooth", self._switch("control_center", "show_bluetooth"))
        self._add_row(c, "Show Brightness", self._switch("control_center", "show_brightness"))
        self._add_row(c, "Show Audio", self._switch("control_center", "show_audio"))
        self._add_row(c, "Show Battery", self._switch("control_center", "show_battery"))
        self._add_row(c, "Show Notifications", self._switch("control_center", "show_notifications"))
        p.pack_start(c, False, False, 0)
        return p

    def _page_effects(self) -> Gtk.Box:
        p = self._new_page("Effects & Picom", "Choose a performance profile and compositor visual settings.")
        c = self._card()
        prof_cb = self._combo("effects", "profile", ["performance", "balanced", "premium"])
        prof_cb.connect("changed", self._on_profile_changed)
        self._add_row(c, "Performance Profile", prof_cb, "performance = lowest CPU/GPU, balanced = default")
        self._add_row(c, "Backend", self._combo("effects", "backend", ["auto", "glx", "xrender", "egl"]), "auto uses XRender on VMs")
        self._add_row(c, "Background Blur", self._switch("effects", "blur_enabled"))
        self._add_row(c, "Blur Method", self._combo("effects", "blur_method", ["dual_kawase", "kernel", "none"]))
        self._add_row(c, "Blur Strength", self._spin_int("effects", "blur_strength", 0, 20, 1))
        self._add_row(c, "Window Shadows", self._switch("effects", "shadows_enabled"))
        self._add_row(c, "Window Corner Radius", self._spin_int("effects", "corner_radius", 0, 28, 1))
        self._add_row(c, "VSync", self._switch("effects", "vsync"))
        self._add_row(c, "Fade Transitions", self._switch("effects", "fading"))
        self._add_row(c, "Compositor Animations", self._switch("effects", "animations"))
        p.pack_start(c, False, False, 0)
        return p

    def _on_profile_changed(self, cb: Gtk.ComboBoxText) -> None:
        name = (cb.get_active_text() or "balanced").strip().lower()
        prof = PROFILES.get(name)
        if not prof:
            return
        # Sync all Effects widgets + Dynamic Island animations toggle immediately.
        for key in ("blur_enabled", "shadows_enabled", "fading", "animations"):
            w = self._widget_refs.get(("effects", key))
            if isinstance(w, Gtk.Switch):
                w.set_active(bool(prof[key]))
        di_anim = self._widget_refs.get(("dynamic_island", "animations_enabled"))
        if isinstance(di_anim, Gtk.Switch):
            di_anim.set_active(bool(prof["animations"]))
        for key in ("blur_strength", "corner_radius"):
            w = self._widget_refs.get(("effects", key))
            if isinstance(w, Gtk.SpinButton):
                w.set_value(int(prof[key]))
        bm = self._widget_refs.get(("effects", "blur_method"))
        if isinstance(bm, Gtk.ComboBoxText):
            for idx, opt in enumerate(("dual_kawase", "kernel", "none")):
                if opt == prof["blur_method"]:
                    bm.set_active(idx)
                    break
        self._status_lbl.set_text(f"Profile selected: {name} (click Save & Apply)")

    def _page_topbar(self) -> Gtk.Box:
        p = self._new_page("Top Menu Bar", "Optional macOS-style floating translucent menu bar.")
        c = self._card()
        self._add_row(c, "Enable Floating Top Bar", self._switch("top_bar", "enabled"), "Separate from Dynamic Island")
        self._add_row(c, "Bar Height (px)", self._spin_int("top_bar", "height", 24, 44, 1))
        self._add_row(c, "Top Margin (px)", self._spin_int("top_bar", "top_margin", 0, 24, 1))
        self._add_row(c, "Side Margin (px)", self._spin_int("top_bar", "side_margin", 0, 80, 2))
        self._add_row(c, "Opacity", self._scale_float("top_bar", "opacity", 0.30, 1.0, 0.05))
        self._add_row(c, "Show KaliOS Logo", self._switch("top_bar", "show_logo"))
        self._add_row(c, "Show App Menu", self._switch("top_bar", "show_app_menu"))
        self._add_row(c, "Show Active App Title", self._switch("top_bar", "show_active_title"))
        self._add_row(c, "Show Indicators", self._switch("top_bar", "show_tray_indicators"))
        self._add_row(c, "Show Clock", self._switch("top_bar", "show_clock"))
        p.pack_start(c, False, False, 0)
        return p

    def _page_dock(self) -> Gtk.Box:
        p = self._new_page("Dock (Plank)", "Customize Plank dock positioning, magnification, and hiding.")
        c = self._card()
        self._add_row(c, "Enable Dock", self._switch("dock", "enabled"))
        self._add_row(c, "Position", self._combo("dock", "position", ["bottom", "left", "right", "top"]))
        self._add_row(c, "Icon Size (px)", self._spin_int("dock", "icon_size", 24, 96, 4))
        self._add_row(c, "Icon Zoom", self._switch("dock", "zoom_enabled"))
        self._add_row(c, "Zoom Percent", self._spin_int("dock", "zoom_percent", 100, 220, 5))
        self._add_row(c, "Auto-Hide Mode", self._combo("dock", "hide_mode", ["intelligent", "autohide", "window-dodge", "none"]))
        self._add_row(c, "Pinned Apps Only", self._switch("dock", "show_pinned_only"))
        p.pack_start(c, False, False, 0)
        return p

    def _page_system(self) -> Gtk.Box:
        p = self._new_page("System & Recovery", "Startup, live restart, defaults, and emergency recovery.")
        c = self._card()
        autostart_sw = Gtk.Switch()
        autostart_sw.set_active(is_autostart_enabled())
        autostart_sw.connect("state-set", self._on_toggle_autostart)
        self._add_row(c, "Start at Login", autostart_sw, "~/.config/autostart/kalios-sonoma.desktop")
        self._add_row(c, "Start Picom Automatically", self._switch("system", "start_picom"))
        self._add_row(c, "Preload Task View & Control Center", self._switch("system", "preload_overlays"), "Off saves ~155 MB RAM (opens on demand)")
        self._add_row(c, "Start Plank Automatically", self._switch("system", "start_plank"))
        self._add_row(c, "Restore XFCE Compositor on Error", self._switch("system", "restore_xfwm_compositor_on_fail"))
        p.pack_start(c, False, False, 0)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        restart_btn = Gtk.Button(label="Restart Interface")
        restart_btn.connect("clicked", lambda *_: self._run_script("restart.sh", "Restarted KaliOS"))
        reset_btn = Gtk.Button(label="Reset Defaults")
        reset_btn.connect("clicked", self._on_reset_defaults)
        restore_btn = Gtk.Button(label="Restore Backup")
        restore_btn.get_style_context().add_class("destructive-action")
        restore_btn.connect("clicked", lambda *_: self._run_script("restore_backup.sh", "Launched restore"))
        actions.pack_start(restart_btn, False, False, 0)
        actions.pack_start(reset_btn, False, False, 0)
        actions.pack_start(restore_btn, False, False, 0)
        p.pack_start(actions, False, False, 0)
        return p

    # ---------------- Actions ----------------

    def _choose_wallpaper(self, entry: Gtk.Entry) -> None:
        dlg = Gtk.FileChooserDialog(
            title="Select Wallpaper", parent=self, action=Gtk.FileChooserAction.OPEN
        )
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        filt = Gtk.FileFilter()
        filt.set_name("Images")
        filt.add_mime_type("image/png")
        filt.add_mime_type("image/jpeg")
        dlg.add_filter(filt)
        if dlg.run() == Gtk.ResponseType.OK:
            entry.set_text(dlg.get_filename() or "")
        dlg.destroy()

    def _generate_wp(self, entry: Gtk.Entry) -> None:
        wp = ensure_default_wallpaper()
        if wp:
            entry.set_text(str(wp))
            self._status_lbl.set_text("Wallpaper generated")
        else:
            self._status_lbl.set_text("Wallpaper generation failed")

    def _on_toggle_autostart(self, _sw: Gtk.Switch, state: bool) -> bool:
        if state:
            enable_autostart()
            self._status_lbl.set_text("Autostart enabled")
        else:
            disable_autostart()
            self._status_lbl.set_text("Autostart disabled")
        return False

    def _on_save_apply(self, *_args) -> None:
        import copy
        import shutil
        import threading

        before = copy.deepcopy(self.cfg.data)
        for (section, key), getter in self._widgets.items():
            try:
                self.cfg.set(section, key, getter(), autosave=False)
            except (TypeError, ValueError, AttributeError) as exc:
                logger.warning("Failed reading %s.%s: %s", section, key, exc)
        if self.cfg.save():
            restart_keys = detect_restart_required_changes(before, self.cfg.data)
            effects_changed = any(k.startswith("effects.") for k in restart_keys)
            prof = self.cfg.get("effects", "profile", "balanced")
            self._status_lbl.set_text("Applying settings live…")

            def _apply_bg() -> None:
                picom_note = ""
                if effects_changed:
                    rep = detect_system()
                    caps = detect_picom_capabilities(is_vm_or_sw=rep.is_vm_or_sw_gpu)
                    gen_conf = generate_picom_config(self.cfg.data, caps, output_path=GENERATED_PICOM_CONF)
                    try:
                        USER_PICOM_CONF.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(gen_conf, USER_PICOM_CONF)
                    except OSError as exc:
                        logger.warning("Failed copying picom config: %s", exc)
                    ok_p, msg_p = restart_picom(
                        gen_conf,
                        restore_xfwm_on_fail=bool(self.cfg.get("system", "restore_xfwm_compositor_on_fail", True)),
                    )
                    picom_note = f" · {'Picom restarted' if ok_p else msg_p}"
                apply_appearance(self.cfg.data, create_backup=True)
                if not self.cfg.get("dock", "use_liquid_dock", True):
                    apply_plank_settings(self.cfg.data)
                reloads = broadcast_settings_reload(force=True)
                reloaded_n = sum(1 for v in reloads.values() if v.get("status") == "reloaded")
                msg = f"Applied {prof} · {reloaded_n} reloaded live{picom_note}"
                non_effects_restart = [k for k in restart_keys if not k.startswith("effects.")]
                if non_effects_restart:
                    msg += f" · Restart needed: {', '.join(non_effects_restart)}"
                GLib.idle_add(self._status_lbl.set_text, msg)

            threading.Thread(target=_apply_bg, daemon=True, name="settings-apply").start()
        else:
            self._status_lbl.set_text("Save failed")

    def _on_reset_defaults(self, *_args) -> None:
        self.cfg.reset_to_defaults()
        reloads = broadcast_settings_reload(force=True)
        reloaded_n = sum(1 for v in reloads.values() if v.get("status") == "reloaded")
        self._status_lbl.set_text(f"Defaults restored ({reloaded_n} reloaded live) — reopen window to refresh controls")

    def _run_script(self, name: str, msg: str) -> None:
        script = PROJECT_ROOT / "scripts" / name
        if script.is_file():
            spawn_detached(["bash", str(script)])
            self._status_lbl.set_text(msg)


def main() -> int:
    cfg = ConfigManager()
    configure_logging("settings", cfg.get("system", "log_level", "INFO"))
    win = KaliOSSettingsWindow(cfg)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
