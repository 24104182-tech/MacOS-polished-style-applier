"""Desktop entry discovery, DockItem dataclass, and icon pixbuf loader for Liquid Glass Dock."""

from __future__ import annotations

import logging
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk

logger = logging.getLogger("kalios.liquid_dock.apps")


@dataclass
class DockItem:
    item_id: str
    name: str
    exec_cmd: str
    icon_ref: str
    working_dir: str = ""
    wm_hints: Tuple[str, ...] = ()
    is_divider_before: bool = False
    is_special: str = ""  # "launchpad", "task_view", "control_center", "settings", "trash"
    pixbuf_cache: Optional[GdkPixbuf.Pixbuf] = None
    scale: float = 1.0
    bounce_offset: float = 0.0
    running: bool = False
    active: bool = False


def parse_desktop_file(path: Path) -> Optional[Tuple[str, str, str, str]]:
    if not path.is_file():
        return None
    name = exec_cmd = icon = work_dir = ""
    in_entry = False
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if line == "[Desktop Entry]":
            in_entry = True
            continue
        if line.startswith("[") and in_entry:
            break
        if not in_entry or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k == "Name" and not name:
            name = v.strip()
        elif k == "Exec" and not exec_cmd:
            exec_cmd = " ".join(tok for tok in v.strip().split() if not tok.startswith("%"))
        elif k == "Icon" and not icon:
            icon = v.strip()
        elif k == "Path" and not work_dir:
            work_dir = v.strip()
    if name and exec_cmd:
        return name, exec_cmd, icon, work_dir
    return None


def discover_dock_items() -> List[DockItem]:
    """Build cohesive macOS dock entries from user's existing XFCE launchers + essentials."""
    items: List[DockItem] = [
        DockItem(
            item_id="launchpad",
            name="Launchpad",
            exec_cmd="xfce4-popup-whiskermenu",
            icon_ref="view-app-grid",
            is_special="launchpad",
        ),
        DockItem(
            item_id="finder",
            name="Files",
            exec_cmd="thunar",
            icon_ref="system-file-manager",
            wm_hints=("thunar",),
        ),
    ]

    panel_dir = Path.home() / ".config" / "xfce4" / "panel"
    preferred_order = [
        ("launcher-5", ("mousepad",)),
        ("launcher-6", ("firefox",)),
        ("launcher-24", ("google-chrome", "chrome")),
        ("launcher-25", ("youtube",)),
        ("launcher-13", ("whatsapp",)),
        ("launcher-15", ("antigravity",)),
        ("launcher-23", ("antigravity ide", "code")),
        ("launcher-26", ("chatgpt",)),
        ("launcher-7", ("qterminal", "xfce4-terminal", "terminal")),
    ]
    found_any = False
    for folder_name, hints in preferred_order:
        ldir = panel_dir / folder_name
        if not ldir.is_dir():
            continue
        desktops = sorted(ldir.glob("*.desktop"))
        if not desktops:
            continue
        parsed = parse_desktop_file(desktops[0])
        if not parsed:
            continue
        name, exec_cmd, icon, work_dir = parsed
        exec_clean = exec_cmd.strip()
        if exec_clean.startswith("./"):
            rel_name = exec_clean[2:]
            candidates = []
            if work_dir:
                candidates.append(Path(work_dir) / rel_name)
            candidates.extend([
                Path.home() / "Antigravity" / "Antigravity IDE" / rel_name,
                Path.home() / "Antigravity" / rel_name,
            ])
            for cand in candidates:
                if cand.exists():
                    exec_cmd = shlex.quote(str(cand))
                    work_dir = str(cand.parent)
                    break
        items.append(
            DockItem(
                item_id=folder_name,
                name=name,
                exec_cmd=exec_cmd,
                icon_ref=icon,
                working_dir=work_dir,
                wm_hints=hints,
            )
        )
        found_any = True

    if not found_any:
        for iid, name, cmd, icon, hints in (
            ("terminal", "Terminal", "qterminal", "org.xfce.terminalemulator", ("qterminal", "terminal")),
            ("firefox", "Firefox", "firefox-esr", "firefox-esr", ("firefox",)),
            ("editor", "Notes", "mousepad", "accessories-text-editor", ("mousepad",)),
        ):
            items.append(DockItem(item_id=iid, name=name, exec_cmd=cmd, icon_ref=icon, wm_hints=hints))

    items.extend([
        DockItem(
            item_id="task_view",
            name="Task View",
            exec_cmd=f"{sys.executable} -m gestures.gesture_manager --action task-view",
            icon_ref="view-grid",
            is_divider_before=True,
            is_special="task_view",
        ),
        DockItem(
            item_id="control_center",
            name="Control Center",
            exec_cmd=f"{sys.executable} -m gestures.gesture_manager --action control-center",
            icon_ref="preferences-system-network",
            is_special="control_center",
        ),
        DockItem(
            item_id="settings",
            name="KaliOS Settings",
            exec_cmd=f"{sys.executable} -m settings_app.main",
            icon_ref="preferences-system",
            is_special="settings",
        ),
        DockItem(
            item_id="trash",
            name="Trash",
            exec_cmd="thunar trash:///",
            icon_ref="user-trash",
            is_special="trash",
        ),
    ])
    return items


def load_icon_pixbuf(icon_ref: str, size: int = 96) -> Optional[GdkPixbuf.Pixbuf]:
    if not icon_ref:
        return None
    try:
        p = Path(icon_ref)
        if p.is_file():
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p), size, size, True)
    except (GLib.Error, OSError, ValueError) as exc:
        logger.debug("Direct icon load failed for %s: %s", icon_ref, exc)
    theme = Gtk.IconTheme.get_default()
    if theme:
        for cand in (icon_ref, icon_ref.lower(), "application-x-executable"):
            try:
                if theme.has_icon(cand):
                    return theme.load_icon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
            except (GLib.Error, ValueError, TypeError) as exc:
                logger.debug("Theme icon load failed for %s: %s", cand, exc)
                continue
    for sub in ("apps/scalable", "places/scalable"):
        base = Path.home() / ".local" / "share" / "icons" / "WhiteSur" / sub
        if base.is_dir():
            for ext in (".svg", ".png"):
                fp = base / f"{icon_ref}{ext}"
                if fp.is_file():
                    try:
                        return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(fp), size, size, True)
                    except (GLib.Error, OSError, ValueError) as exc:
                        logger.debug("WhiteSur fallback icon failed for %s: %s", fp, exc)
    return None
