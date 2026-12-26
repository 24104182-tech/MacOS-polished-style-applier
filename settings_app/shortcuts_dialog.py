"""Lightweight dark GTK 3 Keyboard Shortcuts & Touchpad Gestures Cheat-Sheet (no daemon)."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

SHORTCUT_GROUPS = [
    (
        "KaliOS Navigation",
        [
            ("Super + Tab", "Open Task View (All Windows)"),
            ("Super + D", "Show Desktop / Restore Windows"),
            ("Super + A", "Toggle Control Center (Top-Right)"),
            ("Ctrl + Alt + Left / Right", "Switch Previous / Next Workspace"),
            ("Esc", "Dismiss Task View / Control Center"),
            ("Ctrl + F (in Task View)", "Search Open Windows"),
        ],
    ),
    (
        "Touchpad Gestures (3- & 4-Finger)",
        [
            ("3-Finger Swipe Up", "Open Task View"),
            ("3-Finger Swipe Down", "Show Desktop"),
            ("3-Finger Swipe Left / Right", "Next / Previous Workspace"),
            ("4-Finger Swipe Up", "Mission Control (All Windows)"),
            ("4-Finger Swipe Down", "App Exposé (Active App Windows)"),
            ("4-Finger Swipe Left / Right", "Next / Previous Workspace"),
        ],
    ),
    (
        "Window Snapping & Tiling (XFWM4)",
        [
            ("Super + Left / Right", "Tile Window Left / Right Half"),
            ("Super + Up", "Maximize Window"),
            ("Ctrl + Super + Up / Down", "Tile Top / Bottom Half"),
            ("Super + Numpad 7 / 9 / 1 / 3", "Quarter-Corner Tiling"),
            ("Alt + Tab", "Cycle Windows"),
        ],
    ),
]


class ShortcutsCheatSheet(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="KaliOS Shortcuts & Gestures")
        self.set_default_size(560, 500)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_border_width(14)

        css = Gtk.CssProvider()
        css.load_from_data(
            b"""
            window { background-color: #161922; color: #F5F7FA; }
            .sc-head { font-weight: 700; font-size: 13px; color: #F5A14B; margin-top: 8px; }
            .sc-key { font-family: monospace; font-weight: 700; color: #DCE8FF; background: rgba(255,255,255,0.09); border-radius: 6px; padding: 3px 8px; }
            .sc-desc { color: #C6CDD8; font-size: 12px; }
            """
        )
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        settings = Gtk.Settings.get_default()
        if settings:
            settings.set_property("gtk-application-prefer-dark-theme", True)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        for title, items in SHORTCUT_GROUPS:
            hdr = Gtk.Label(label=title, xalign=0.0)
            hdr.get_style_context().add_class("sc-head")
            box.pack_start(hdr, False, False, 2)
            for key, desc in items:
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                kl = Gtk.Label(label=key, xalign=0.0)
                kl.set_size_request(220, -1)
                kl.get_style_context().add_class("sc-key")
                dl = Gtk.Label(label=desc, xalign=0.0)
                dl.get_style_context().add_class("sc-desc")
                row.pack_start(kl, False, False, 0)
                row.pack_start(dl, True, True, 0)
                box.pack_start(row, False, False, 0)

        sc.add(box)
        self.add(sc)
        self.connect("key-press-event", lambda _w, ev: self.destroy() if ev.keyval == Gdk.KEY_Escape else False)


def main() -> int:
    win = ShortcutsCheatSheet()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
