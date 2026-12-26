"""Window enumeration, focus, restore, and close operations via Wnck 3.0."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional

from task_view.desktop_manager import _flush_gtk, get_screen

try:
    import gi
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck  # type: ignore
except (ImportError, ValueError):
    Wnck = None

IGNORED_TITLES = (
    "KaliOS Dynamic Island",
    "KaliOS Liquid Dock",
    "KaliOS Top Bar",
    "KaliOS Task View",
    "KaliOS Control Center",
    "KaliOS Cursor Overlay",
)


@dataclass
class WindowEntry:
    xid: int
    title: str
    app_name: str
    class_name: str
    workspace_index: int  # -1 if sticky/all
    minimized: bool
    active: bool
    geometry: tuple[int, int, int, int]
    wnck_window: object = None


def list_windows(workspace_filter: Optional[int] = None) -> List[WindowEntry]:
    """Return eligible open application windows sorted with active window first."""
    scr = get_screen()
    if scr is None or Wnck is None:
        return []
    active = scr.get_active_window()
    entries: List[WindowEntry] = []

    for w in scr.get_windows() or []:
        wtype = w.get_window_type()
        if wtype in (
            Wnck.WindowType.DESKTOP,
            Wnck.WindowType.DOCK,
            Wnck.WindowType.MENU,
            Wnck.WindowType.SPLASHSCREEN,
            Wnck.WindowType.TOOLBAR,
            Wnck.WindowType.UTILITY,
        ):
            continue
        if w.is_skip_tasklist():
            continue
        title = (w.get_name() or "").strip()
        if any(ign in title for ign in IGNORED_TITLES):
            continue
        ws = w.get_workspace()
        ws_idx = ws.get_number() if ws is not None else -1
        if workspace_filter is not None and ws_idx != -1 and ws_idx != workspace_filter:
            continue
        app = w.get_application()
        app_name = (app.get_name() if app else "") or (w.get_class_group_name() or "Application")
        cls = w.get_class_group_name() or ""
        try:
            geo = tuple(int(v) for v in w.get_geometry())
        except (AttributeError, TypeError, ValueError):
            geo = (0, 0, 0, 0)
        entries.append(
            WindowEntry(
                xid=int(w.get_xid()),
                title=title or app_name,
                app_name=app_name,
                class_name=cls,
                workspace_index=ws_idx,
                minimized=bool(w.is_minimized()),
                active=(w == active),
                geometry=geo,  # type: ignore[arg-type]
                wnck_window=w,
            )
        )

    entries.sort(key=lambda e: (not e.active, e.minimized, e.workspace_index, e.app_name.lower()))
    return entries


def focus_window(xid: int) -> bool:
    scr = get_screen()
    if scr is None:
        return False
    ts = int(time.time())
    for w in scr.get_windows() or []:
        if int(w.get_xid()) == int(xid):
            ws = w.get_workspace()
            if ws is not None:
                ws.activate(ts)
            if w.is_minimized():
                w.unminimize(ts)
            w.activate(ts)
            _flush_gtk()
            return True
    return False


def close_window(xid: int) -> bool:
    scr = get_screen()
    if scr is None:
        return False
    ts = int(time.time())
    for w in scr.get_windows() or []:
        if int(w.get_xid()) == int(xid):
            w.close(ts)
            _flush_gtk()
            return True
    return False
