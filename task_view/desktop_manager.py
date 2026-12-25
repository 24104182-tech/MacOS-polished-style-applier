"""Virtual desktop (XFCE workspace) manager backed by Wnck 3.0."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional

try:
    import gi
    gi.require_version("Wnck", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, Wnck  # type: ignore
except (ImportError, ValueError):
    Gtk = None
    Wnck = None


@dataclass
class DesktopInfo:
    index: int
    name: str
    active: bool
    window_count: int


def _flush_gtk() -> None:
    if Gtk is None:
        return
    try:
        while Gtk.events_pending():
            Gtk.main_iteration()
    except (RuntimeError, AttributeError):
        pass


def get_screen():
    if Wnck is None:
        return None
    try:
        scr = Wnck.Screen.get_default()
        if scr is not None:
            scr.force_update()
            _flush_gtk()
        return scr
    except (RuntimeError, AttributeError, TypeError):
        return None


def list_desktops() -> List[DesktopInfo]:
    scr = get_screen()
    if scr is None:
        return []
    count = scr.get_workspace_count()
    active_ws = scr.get_active_workspace()
    active_idx = active_ws.get_number() if active_ws else 0
    windows = scr.get_windows() or []

    counts: dict[int, int] = {i: 0 for i in range(count)}
    for w in windows:
        if w.get_window_type() in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK):
            continue
        if w.is_skip_tasklist():
            continue
        ws = w.get_workspace()
        if ws is None:
            for i in counts:
                counts[i] += 1
        elif ws.get_number() in counts:
            counts[ws.get_number()] += 1

    out: List[DesktopInfo] = []
    for i in range(count):
        ws = scr.get_workspace(i)
        name = (ws.get_name() or f"Desktop {i + 1}") if ws else f"Desktop {i + 1}"
        out.append(DesktopInfo(index=i, name=name, active=(i == active_idx), window_count=counts.get(i, 0)))
    return out


def switch_desktop(index: int) -> bool:
    scr = get_screen()
    if scr is None:
        return False
    count = scr.get_workspace_count()
    if not (0 <= index < count):
        return False
    ws = scr.get_workspace(index)
    if ws is None:
        return False
    ws.activate(int(time.time()))
    _flush_gtk()
    return True


def move_window_to_desktop(xid: int, desktop_index: int) -> bool:
    scr = get_screen()
    if scr is None:
        return False
    ws = scr.get_workspace(desktop_index)
    if ws is None:
        return False
    for w in scr.get_windows() or []:
        if int(w.get_xid()) == int(xid):
            w.move_to_workspace(ws)
            _flush_gtk()
            return True
    return False
