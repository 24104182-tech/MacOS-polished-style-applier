"""Drawer list renderers for Control Center (Wi-Fi, Bluetooth, Audio Sinks, Notifications)."""

from __future__ import annotations

import threading
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from control_center.backends import set_default_sink


def clear_box(box: Gtk.Box) -> None:
    for child in box.get_children():
        box.remove(child)


def render_wifi_drawer(
    box: Gtk.Box,
    nets,
    wifi_on: bool,
    wifi_ctrl,
    on_refresh: Callable[[], None],
    on_reload_drawer: Callable[[str, bool], None],
) -> None:
    clear_box(box)
    if not nets:
        lbl = Gtk.Label(label="No Wi-Fi networks found" if wifi_on else "Wi-Fi is turned off", xalign=0.0)
        lbl.get_style_context().add_class("cc-sub")
        box.pack_start(lbl, False, False, 4)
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
                    wifi_ctrl.disconnect_active() if net.active else wifi_ctrl.connect(net.ssid),
                    on_refresh(),
                    GLib.idle_add(on_reload_drawer, "wifi", False),
                ),
                daemon=True,
            ).start(),
        )
        box.pack_start(row, False, False, 0)
    box.show_all()


def render_bt_drawer(
    box: Gtk.Box,
    devs,
    bt_ctrl,
    on_refresh: Callable[[], None],
    on_reload_drawer: Callable[[str, bool], None],
) -> None:
    clear_box(box)
    if not devs:
        lbl = Gtk.Label(label="No paired Bluetooth devices. Click Manager to pair.", xalign=0.0)
        lbl.set_line_wrap(True)
        lbl.get_style_context().add_class("cc-sub")
        box.pack_start(lbl, False, False, 4)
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
                    bt_ctrl.disconnect(dev.mac) if dev.connected else bt_ctrl.connect(dev.mac),
                    on_refresh(),
                    GLib.idle_add(on_reload_drawer, "bt", False),
                ),
                daemon=True,
            ).start(),
        )
        box.pack_start(row, False, False, 0)
    box.show_all()


def render_audio_drawer(
    box: Gtk.Box,
    sinks,
    on_refresh: Callable[[], None],
    on_reload_drawer: Callable[[str, bool], None],
) -> None:
    clear_box(box)
    if not sinks:
        lbl = Gtk.Label(label="No audio output devices reported.", xalign=0.0)
        lbl.get_style_context().add_class("cc-sub")
        box.pack_start(lbl, False, False, 4)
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
                target=lambda: (set_default_sink(sname), on_refresh(), GLib.idle_add(on_reload_drawer, "audio", False)),
                daemon=True,
            ).start(),
        )
        box.pack_start(row, False, False, 0)
    box.show_all()


def render_notifications_drawer(box: Gtk.Box, dnd_on: bool, notifs_ctrl) -> None:
    clear_box(box)
    status_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    status_card.get_style_context().add_class("cc-row-card")
    t = Gtk.Label(label="Do Not Disturb is ON" if dnd_on else "Notifications active", xalign=0.0)
    t.get_style_context().add_class("cc-title")
    s = Gtk.Label(label="xfce4-notifyd running" if notifs_ctrl.daemon_running() else "Daemon offline", xalign=0.0)
    s.get_style_context().add_class("cc-muted")
    status_card.pack_start(t, False, False, 0)
    status_card.pack_start(s, False, False, 0)
    box.pack_start(status_card, False, False, 0)

    items = notifs_ctrl.list_items()
    if not items:
        empty = Gtk.Label(
            label="No recent notifications in cache.\nUse Wi-Fi ▾, Bluetooth ▾, or Audio ▾ above for live connections.",
            xalign=0.0,
        )
        empty.set_line_wrap(True)
        empty.get_style_context().add_class("cc-sub")
        box.pack_start(empty, False, False, 4)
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
            box.pack_start(card, False, False, 0)
    box.show_all()
