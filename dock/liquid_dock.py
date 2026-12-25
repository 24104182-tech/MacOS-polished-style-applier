"""Standalone GTK 3.0 + Cairo macOS Liquid Glass floating dock with synchronized auto-hide."""

from __future__ import annotations

import json
import logging
import math
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

try:
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck  # type: ignore
except Exception:
    Wnck = None

from core import PROJECT_ROOT
from core.config_manager import ConfigManager
from core.panel_sync import DOCK_IPC_SOCKET_PATH, broadcast_panel_visibility
from core.process_manager import is_running, remove_pid, resolve_app_launcher_cmd, spawn_detached, write_pid
from dynamic_island.animations import AnimationEngine, ease_out_cubic, lerp
from dynamic_island.widgets import draw_liquid_glass_pill, rounded_rect

logger = logging.getLogger("kalios.liquid_dock")

SHADOW_PAD_X = 24
SHADOW_PAD_TOP = 38  # Room for magnified hover icons + tooltip pill
SHADOW_PAD_BOT = 18  # Keeps soft drop shadow unclipped beneath floating gap


@dataclass
class DockItem:
    item_id: str
    name: str
    exec_cmd: str
    icon_ref: str
    working_dir: str = ""
    wm_hints: Tuple[str, ...] = ()
    is_divider_before: bool = False
    is_special: str = ""  # "launchpad", "settings", "trash"
    pixbuf_cache: Optional[GdkPixbuf.Pixbuf] = None
    scale: float = 1.0
    bounce_offset: float = 0.0
    running: bool = False
    active: bool = False


def _parse_desktop_file(path: Path) -> Optional[Tuple[str, str, str, str]]:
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
            # Strip freedesktop field codes (%u, %U, %f, %F, etc.)
            exec_cmd = " ".join(tok for tok in v.strip().split() if not tok.startswith("%"))
        elif k == "Icon" and not icon:
            icon = v.strip()
        elif k == "Path" and not work_dir:
            work_dir = v.strip()
    if name and exec_cmd:
        return name, exec_cmd, icon, work_dir
    return None


def _discover_dock_items() -> List[DockItem]:
    """Build cohesive macOS dock entries from user's existing XFCE launchers + essentials."""
    items: List[DockItem] = []
    # 1. Launchpad (Whisker Menu / Appfinder)
    items.append(
        DockItem(
            item_id="launchpad",
            name="Launchpad",
            exec_cmd="xfce4-popup-whiskermenu",
            icon_ref="view-app-grid",
            is_special="launchpad",
        )
    )
    # 2. Finder (Thunar)
    items.append(
        DockItem(
            item_id="finder",
            name="Files",
            exec_cmd="thunar",
            icon_ref="system-file-manager",
            wm_hints=("thunar",),
        )
    )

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
        parsed = _parse_desktop_file(desktops[0])
        if not parsed:
            continue
        name, exec_cmd, icon, work_dir = parsed
        # Resolve relative executables (e.g. ./antigravity-ide) against desktop Path=.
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

    # Divider + Task View + Control Center + Settings + Trash
    items.append(
        DockItem(
            item_id="task_view",
            name="Task View",
            exec_cmd=f"{sys.executable} -m gestures.gesture_manager --action task-view",
            icon_ref="view-grid",
            is_divider_before=True,
            is_special="task_view",
        )
    )
    items.append(
        DockItem(
            item_id="control_center",
            name="Control Center",
            exec_cmd=f"{sys.executable} -m gestures.gesture_manager --action control-center",
            icon_ref="preferences-system-network",
            is_special="control_center",
        )
    )
    items.append(
        DockItem(
            item_id="settings",
            name="KaliOS Settings",
            exec_cmd=f"{sys.executable} -m settings_app.main",
            icon_ref="preferences-system",
            is_special="settings",
        )
    )
    items.append(
        DockItem(
            item_id="trash",
            name="Trash",
            exec_cmd="thunar trash:///",
            icon_ref="user-trash",
            is_special="trash",
        )
    )
    return items


def _load_icon_pixbuf(icon_ref: str, size: int = 96) -> Optional[GdkPixbuf.Pixbuf]:
    if not icon_ref:
        return None
    try:
        p = Path(icon_ref)
        if p.is_file():
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p), size, size, True)
    except Exception:
        pass
    theme = Gtk.IconTheme.get_default()
    if theme:
        for cand in (icon_ref, icon_ref.lower(), "application-x-executable"):
            try:
                if theme.has_icon(cand):
                    return theme.load_icon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
            except Exception:
                continue
    # Fallback direct search in WhiteSur
    for sub in ("apps/scalable", "places/scalable"):
        base = Path.home() / ".local" / "share" / "icons" / "WhiteSur" / sub
        if base.is_dir():
            for ext in (".svg", ".png"):
                fp = base / f"{icon_ref}{ext}"
                if fp.is_file():
                    try:
                        return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(fp), size, size, True)
                    except Exception:
                        pass
    return None


class LiquidGlassDock(Gtk.Window):
    """Floating cobalt Liquid Glass macOS dock sitting 10px above the bottom edge."""

    BASE_ICON = 44.0
    MAX_ZOOM = 1.38
    ICON_GAP = 10.0
    DIVIDER_W = 16.0
    PAD_X = 16.0
    DOCK_H = 62.0
    BOTTOM_GAP = 10  # True macOS floating gap above bottom screen edge!

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.cfg = config_mgr
        self.items: List[DockItem] = _discover_dock_items()
        for it in self.items:
            it.pixbuf_cache = _load_icon_pixbuf(it.icon_ref, size=96)

        self._hovered_idx: int = -1
        self._mouse_x: float = -999.0
        self._hovered: bool = False
        # Default to tucked when hide_mode is "autohide" so the dock never stays open without cursor hover.
        start_hidden = str(self.cfg.get("dock", "hide_mode", "autohide")).lower() == "autohide"
        self._auto_hidden: bool = start_hidden
        self._sync_forced_show: bool = False
        self._hide_progress: float = 1.0 if start_hidden else 0.0  # 0 = visible, 1 = tucked
        self._hide_timer_id: Optional[int] = None
        self._last_input_rect: Optional[Tuple[int, int, int, int]] = None
        self._has_rgba = False
        self._wnck_screen = None
        self._wnck_active = None
        self._wnck_handlers: List[int] = []
        self._item_rects: List[Tuple[float, float, float, float, int]] = []
        self._refresh_pending_id: Optional[int] = None

        self.anim = AnimationEngine(enabled=True, speed=1.0, fps=60)
        self._setup_window()
        self._setup_wnck()
        self._update_geometry()

    def _setup_window(self) -> None:
        self.set_title("KaliOS Liquid Dock")
        self.set_role("kalios-liquid-dock")
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            self.set_wmclass("kalios-liquid-dock", "KaliOS-Liquid-Dock")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_app_paintable(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.stick()
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_accept_focus(False)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)
            self._has_rgba = bool(screen.is_composited())

        css = Gtk.CssProvider()
        css.load_from_data(b"window, #kalios-dock-area { background-color: transparent; background: none; }")
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.area = Gtk.DrawingArea()
        self.area.set_name("kalios-dock-area")
        self.area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        self.area.connect("draw", self._on_draw)
        self.area.connect("motion-notify-event", self._on_motion)
        self.area.connect("enter-notify-event", self._on_enter)
        self.area.connect("leave-notify-event", self._on_leave)
        self.area.connect("button-press-event", self._on_click)
        self.add(self.area)

        self.connect("realize", lambda *_: self._reposition())
        self.connect("destroy", lambda *_: self.anim.stop_all())
        display = Gdk.Display.get_default()
        if display:
            display.connect("monitor-added", lambda *_: GLib.idle_add(self._update_geometry))
            display.connect("monitor-removed", lambda *_: GLib.idle_add(self._update_geometry))
        if screen:
            screen.connect("size-changed", lambda *_: GLib.idle_add(self._update_geometry))
            screen.connect("composited-changed", self._on_composited_changed)

    def _on_composited_changed(self, screen: Gdk.Screen) -> None:
        self._has_rgba = bool(screen.is_composited())
        self.queue_draw()

    def _target_monitor(self) -> Tuple[int, int, int, int]:
        display = Gdk.Display.get_default()
        if display is None:
            return 0, 0, 1366, 768
        mon = display.get_primary_monitor() or (display.get_monitor(0) if display.get_n_monitors() > 0 else None)
        if mon is None:
            return 0, 0, 1366, 768
        g = mon.get_geometry()
        return g.x, g.y, g.width, g.height

    def _compute_dock_width(self) -> float:
        w = self.PAD_X * 2
        for i, it in enumerate(self.items):
            if it.is_divider_before:
                w += self.DIVIDER_W
            w += self.BASE_ICON
            if i < len(self.items) - 1:
                w += self.ICON_GAP
        return w

    def _update_geometry(self) -> bool:
        dock_w = self._compute_dock_width()
        win_w = int(math.ceil(dock_w + SHADOW_PAD_X * 2 + 48))
        win_h = int(math.ceil(self.DOCK_H + SHADOW_PAD_TOP + SHADOW_PAD_BOT))
        self.set_size_request(win_w, win_h)
        self.resize(win_w, win_h)
        self._reposition(win_w, win_h)
        return False

    def _reposition(self, win_w: Optional[int] = None, win_h: Optional[int] = None) -> None:
        if win_w is None or win_h is None:
            win_w, win_h = self.get_size()
        mx, my, mw, mh = self._target_monitor()
        x = mx + int((mw - win_w) / 2)
        y = my + mh - win_h + SHADOW_PAD_BOT - self.BOTTOM_GAP
        self.move(x, y)
        self.set_keep_above(True)

    # ---------------- Wnck running-app dots + intelligent auto-hide ----------------

    def _setup_wnck(self) -> None:
        if Wnck is None:
            return
        try:
            screen = Wnck.Screen.get_default()
            if screen is None:
                return
            self._wnck_screen = screen
            screen.connect("active-window-changed", self._on_active_changed)
            screen.connect("window-opened", lambda *_: self._schedule_refresh_running_apps())
            screen.connect("window-closed", lambda *_: self._schedule_refresh_running_apps())
            GLib.timeout_add(450, lambda: (self._refresh_running_apps(), self._evaluate_visibility(), False)[2])
        except Exception as exc:
            logger.debug("Wnck unavailable in Liquid Dock: %s", exc)

    def _schedule_refresh_running_apps(self) -> None:
        if self._refresh_pending_id is not None:
            return
        self._refresh_pending_id = GLib.timeout_add(160, self._run_debounced_refresh)

    def _run_debounced_refresh(self) -> bool:
        self._refresh_pending_id = None
        self._refresh_running_apps()
        return False

    def _on_active_changed(self, screen, _prev) -> None:
        if self._wnck_active is not None:
            for hid in self._wnck_handlers:
                try:
                    self._wnck_active.disconnect(hid)
                except Exception:
                    pass
        self._wnck_handlers.clear()
        self._wnck_active = screen.get_active_window()
        if self._wnck_active is not None:
            try:
                self._wnck_handlers.append(
                    self._wnck_active.connect("state-changed", lambda *_: GLib.idle_add(self._evaluate_visibility))
                )
                self._wnck_handlers.append(
                    self._wnck_active.connect("geometry-changed", lambda *_: GLib.idle_add(self._evaluate_visibility))
                )
            except Exception:
                pass
        self._refresh_running_apps()
        self._evaluate_visibility()

    def _refresh_running_apps(self) -> None:
        if self._wnck_screen is None:
            return
        wins = self._wnck_screen.get_windows() or []
        active = self._wnck_screen.get_active_window()
        for it in self.items:
            it.running = False
            it.active = False
            if not it.wm_hints:
                continue
            for w in wins:
                if w.get_window_type() in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK):
                    continue
                cls = (w.get_class_group_name() or "").lower()
                title = (w.get_name() or "").lower()
                if any(h in cls or h in title for h in it.wm_hints):
                    it.running = True
                    if w == active:
                        it.active = True
        self.area.queue_draw()

    _IGNORED_CLASSES = frozenset({
        "kalios-liquid-dock",
        "kalios-dynamic-island",
        "kalios-control-center",
        "kalios-status-pill",
        "kalios-task-view",
        "kalios-top-bar",
    })

    def _pointer_inside_dock(self) -> bool:
        try:
            display = Gdk.Display.get_default()
            if display is None:
                return False
            seat = display.get_default_seat()
            ptr = seat.get_pointer() if seat else None
            if ptr is None:
                return False
            _, px, py = ptr.get_position()
            wx, wy = self.get_position()
            ww, wh = self.get_size()
            _, my, _, mh = self._target_monitor()
            bottom_edge = my + mh
            if self._hide_progress >= 0.9:
                # Trigger strip sits inside the visible bottom 12px of the screen.
                return (wx + 12) <= px <= (wx + ww - 12) and (bottom_edge - 12) <= py <= bottom_edge
            return (wx - 4) <= px <= (wx + ww + 4) and (wy + SHADOW_PAD_TOP - 28) <= py <= bottom_edge
        except Exception:
            return False

    def _should_auto_hide(self) -> bool:
        hide_mode = str(self.cfg.get("dock", "hide_mode", "autohide")).lower()
        if hide_mode == "none":
            return False
        if hide_mode == "autohide":
            # Pure macOS-style auto-hide: hidden unless pointer is hovering dock or synced by top panel.
            return True
        # "intelligent" fallback mode: hide when active window is fullscreen, maximized, or overlaps dock.
        if self._wnck_screen is None:
            return False
        win = self._wnck_screen.get_active_window()
        if win is None:
            return False
        wtype = win.get_window_type()
        wcls = (win.get_class_group_name() or "").lower()
        if wtype in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK) or wcls in self._IGNORED_CLASSES:
            return False
        if win.is_fullscreen() or win.is_maximized():
            return True
        try:
            wx, wy, ww, wh = win.get_geometry()
            _, my, _, mh = self._target_monitor()
            if (wy + wh) > (my + mh - self.DOCK_H - self.BOTTOM_GAP - 6):
                return True
        except Exception:
            pass
        return False

    def _evaluate_visibility(self) -> bool:
        if self._hovered and not self._pointer_inside_dock():
            self._hovered = False
        if self._hovered or self._sync_forced_show:
            self._set_hidden(False)
            return False
        self._set_hidden(self._should_auto_hide())
        return False

    def _set_hidden(self, hidden: bool) -> None:
        if hidden == self._auto_hidden:
            return
        self._auto_hidden = hidden
        target = 1.0 if hidden else 0.0
        if not hidden:
            self.set_keep_above(True)
        self.anim.animate(
            "dock_hide",
            self._hide_progress,
            target,
            0.22,
            self._on_hide_step,
            easing=ease_out_cubic,
        )

    def _on_hide_step(self, val: float) -> None:
        self._hide_progress = max(0.0, min(1.0, val))
        if self._hide_progress >= 0.99 and not self._hovered:
            self._hovered_idx = -1
            for it in self.items:
                it.scale = 1.0
        self.area.queue_draw()

    # ---------------- Synchronized IPC ----------------

    def sync_show(self) -> None:
        self._cancel_hide_timer()
        self._sync_forced_show = True
        self._set_hidden(False)
        # Safety net: if peer forgets sync_hide (e.g. crash/fast exit), recheck after 2.5s.
        self._hide_timer_id = GLib.timeout_add(2500, self._safety_release_sync)

    def _safety_release_sync(self) -> bool:
        self._hide_timer_id = None
        if not self._hovered and self._sync_forced_show:
            self._sync_forced_show = False
            self._evaluate_visibility()
        return False

    def sync_hide(self) -> None:
        self._sync_forced_show = False
        if not self._hovered:
            self._schedule_hide()

    def _cancel_hide_timer(self) -> None:
        if self._hide_timer_id is not None:
            GLib.source_remove(self._hide_timer_id)
            self._hide_timer_id = None

    def _schedule_hide(self) -> None:
        self._cancel_hide_timer()
        self._hide_timer_id = GLib.timeout_add(420, self._delayed_hide_check)

    def _delayed_hide_check(self) -> bool:
        self._hide_timer_id = None
        if self._pointer_inside_dock():
            self._hovered = True
            self._hide_timer_id = GLib.timeout_add(500, self._delayed_hide_check)
            return False
        self._hovered = False
        if not self._sync_forced_show:
            self._evaluate_visibility()
        return False

    # ---------------- Input Mask & Events ----------------

    def _sync_input_shape(self, x: float, y: float, w: float, h: float) -> None:
        gdk_win = self.get_window()
        if gdk_win is None:
            return
        rect = (int(round(x)), int(round(y)), max(1, int(round(w))), max(1, int(round(h))))
        if rect == self._last_input_rect:
            return
        self._last_input_rect = rect
        try:
            region = cairo.Region(cairo.RectangleInt(*rect))
            gdk_win.input_shape_combine_region(region, 0, 0)
        except Exception:
            pass

    def _on_enter(self, _w, _ev) -> bool:
        self._hovered = True
        self._cancel_hide_timer()
        if self._auto_hidden:
            self._set_hidden(False)
        # Synchronize: show TOP panel at the exact same moment!
        broadcast_panel_visibility(True, source="liquid_dock")
        return False

    def _on_leave(self, _w, _ev) -> bool:
        self._hovered = False
        self._hovered_idx = -1
        self._mouse_x = -999.0
        for it in self.items:
            it.scale = 1.0
        self.area.queue_draw()
        # Synchronize: ask TOP panel to tuck away too (if not hovered)!
        broadcast_panel_visibility(False, source="liquid_dock")
        self._schedule_hide()
        return False

    def _on_motion(self, _w, ev) -> bool:
        self._mouse_x = ev.x
        best = -1
        best_dist = 1e9
        for x, y, w, h, idx in self._item_rects:
            cx = x + w / 2.0
            d = abs(ev.x - cx)
            if d < best_dist and d <= w * 0.8:
                best_dist = d
                best = idx
        self._hovered_idx = best
        # Smooth macOS wave zoom across nearby icons
        for x, _y, w, _h, idx in self._item_rects:
            cx = x + w / 2.0
            dist = abs(ev.x - cx)
            if dist < 92.0 and not self._auto_hidden:
                factor = math.cos((dist / 92.0) * (math.pi / 2.0))
                self.items[idx].scale = 1.0 + (self.MAX_ZOOM - 1.0) * (factor ** 1.6)
            else:
                self.items[idx].scale = 1.0
        self.area.queue_draw()
        return False

    def _on_click(self, _w, ev) -> bool:
        if ev.button == 3:
            self._open_menu(ev)
            return True
        if ev.button != 1:
            return False
        for x, y, w, h, idx in self._item_rects:
            if x - 4 <= ev.x <= x + w + 4 and y - 24 <= ev.y <= y + h + 8:
                self._launch_item(self.items[idx])
                return True
        return False

    def _trigger_bounce(self, item: DockItem) -> None:
        if not bool(self.cfg.get("dynamic_island", "animations_enabled", True)):
            return
        start_ts = time.monotonic()

        def _tick() -> bool:
            elapsed = time.monotonic() - start_ts
            if elapsed >= 2.0 or (elapsed >= 0.45 and item.running):
                item.bounce_offset = 0.0
                self.area.queue_draw()
                return False
            # Decaying macOS-style vertical hop (smooth damped |sin|).
            amp = 14.0 * max(0.0, 1.0 - elapsed / 2.0)
            item.bounce_offset = -abs(math.sin(elapsed * math.pi * 2.6)) * amp
            self.area.queue_draw()
            return True

        GLib.timeout_add(24, _tick)

    def _launch_item(self, item: DockItem) -> None:
        # Focus existing window if already running (for normal apps).
        if item.running and self._wnck_screen is not None and not item.is_special:
            for w in self._wnck_screen.get_windows() or []:
                cls = (w.get_class_group_name() or "").lower()
                title = (w.get_name() or "").lower()
                if any(h in cls or h in title for h in item.wm_hints):
                    try:
                        w.activate(int(time.time()))
                        return
                    except Exception:
                        pass
        if not item.running:
            self._trigger_bounce(item)
        try:
            if item.is_special == "launchpad":
                spawn_detached(resolve_app_launcher_cmd())
            elif item.is_special == "settings":
                spawn_detached([sys.executable, "-m", "settings_app.main"], cwd=str(PROJECT_ROOT))
            else:
                parts = shlex.split(item.exec_cmd)
                env = os.environ.copy()
                if item.is_special in ("task_view", "control_center"):
                    env["PYTHONPATH"] = f"{PROJECT_ROOT}:{env.get('PYTHONPATH', '')}"
                cwd_target = (
                    str(PROJECT_ROOT)
                    if item.is_special in ("task_view", "control_center")
                    else (item.working_dir if item.working_dir and Path(item.working_dir).is_dir() else None)
                )
                spawn_detached(parts, cwd=cwd_target, env=env)
        except Exception as exc:
            logger.warning("Failed launching %s (%s): %s", item.name, item.exec_cmd, exc)

    def _open_menu(self, ev) -> None:
        menu = Gtk.Menu()
        for label, cb in (
            ("Open KaliOS Settings…", lambda: self._launch_item(DockItem("s", "Settings", "", "", is_special="settings"))),
            ("Show Desktop", self._toggle_show_desktop),
            ("Restart Interface", lambda: spawn_detached(["bash", str(PROJECT_ROOT / "scripts" / "restart.sh")])),
            ("Quit Liquid Dock", Gtk.main_quit),
        ):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda _m, fn=cb: fn())
            menu.append(mi)
        menu.show_all()
        menu.popup_at_pointer(ev)

    def _toggle_show_desktop(self) -> None:
        if self._wnck_screen is not None:
            try:
                cur = self._wnck_screen.get_showing_desktop()
                self._wnck_screen.toggle_showing_desktop(not cur)
            except Exception:
                pass

    # ---------------- Rendering ----------------

    def _on_draw(self, _widget, cr: cairo.Context) -> bool:
        alloc = self.area.get_allocation()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.rectangle(0, 0, alloc.width, alloc.height)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)

        self._item_rects.clear()
        dock_w = self._compute_dock_width()
        dock_x = (alloc.width - dock_w) / 2.0
        dock_y = SHADOW_PAD_TOP

        # Tucked state: slim glowing bottom-center Liquid Glass bar INSIDE the visible screen edge.
        bottom_off = max(0.0, float(SHADOW_PAD_BOT - self.BOTTOM_GAP))
        screen_bot_local = alloc.height - bottom_off
        if self._hide_progress >= 0.92:
            bar_w = 180.0
            bx = (alloc.width - bar_w) / 2.0
            by = screen_bot_local - 6.0
            # Wide easy-hit trigger strip flush at the visible bottom edge (never blocks app controls).
            self._sync_input_shape(max(0.0, dock_x - 16.0), max(0.0, screen_bot_local - 10.0), dock_w + 32.0, 12.0)
            rounded_rect(cr, bx, by, bar_w, 4.5, 2.5)
            cr.set_source_rgba(0.88, 0.94, 1.0, 0.56)
            cr.fill()
            return True

        slide_y = lerp(0.0, self.DOCK_H + self.BOTTOM_GAP + 8.0, self._hide_progress)
        dy = dock_y + slide_y

        # Restrict input strictly to dock pill + hover icon headroom (passes clicks outside straight through!).
        self._sync_input_shape(dock_x - 8, max(0.0, dy - 26), dock_w + 16, self.DOCK_H + 34)

        tint = str(self.cfg.get("dynamic_island", "glass_tint", "#14265E"))
        rim = str(self.cfg.get("appearance", "rim_color", "#DCE8FF"))
        draw_liquid_glass_pill(
            cr,
            dock_x,
            dy,
            dock_w,
            self.DOCK_H,
            radius=22.0,
            tint_hex=tint,
            opacity=0.40 if self._has_rgba else 0.88,
            rim_opacity=0.48,
            shadow_enabled=True,
            rim_hex=rim,
        )

        # Draw icons centered horizontally with smooth zoom rising from bottom baseline.
        cur_x = dock_x + self.PAD_X
        base_y_bottom = dy + self.DOCK_H - 9.0
        hovered_tooltip: Optional[Tuple[str, float, float]] = None

        for idx, it in enumerate(self.items):
            if it.is_divider_before:
                lx = cur_x + self.DIVIDER_W / 2.0 - 3.0
                cr.set_source_rgba(0.85, 0.92, 1.0, 0.30)
                cr.set_line_width(1.0)
                cr.move_to(lx, dy + 14.0)
                cr.line_to(lx, dy + self.DOCK_H - 14.0)
                cr.stroke()
                cur_x += self.DIVIDER_W

            sz = self.BASE_ICON * it.scale
            cx = cur_x + self.BASE_ICON / 2.0
            ix = cx - sz / 2.0
            iy = base_y_bottom - sz + it.bounce_offset
            self._item_rects.append((cur_x, dy + 6.0, self.BASE_ICON, self.BASE_ICON, idx))

            if it.pixbuf_cache is not None:
                pw, ph = it.pixbuf_cache.get_width(), it.pixbuf_cache.get_height()
                cr.save()
                cr.translate(ix, iy)
                cr.scale(sz / float(pw), sz / float(ph))
                Gdk.cairo_set_source_pixbuf(cr, it.pixbuf_cache, 0, 0)
                cr.paint()
                cr.restore()
            else:
                rounded_rect(cr, ix, iy, sz, sz, sz * 0.24)
                cr.set_source_rgba(0.36, 0.60, 1.0, 0.85)
                cr.fill()

            # Glowing active running indicator dot below icon
            if it.running:
                dot_y = dy + self.DOCK_H - 4.2
                cr.new_sub_path()
                cr.arc(cx, dot_y, 2.3 if it.active else 1.8, 0, 2 * math.pi)
                cr.set_source_rgba(0.92, 0.96, 1.0, 0.98 if it.active else 0.62)
                cr.fill()

            if idx == self._hovered_idx and self._hide_progress < 0.15:
                hovered_tooltip = (it.name, cx, iy - 10.0)

            cur_x += self.BASE_ICON + (self.ICON_GAP if idx < len(self.items) - 1 else 0.0)

        # Crisp frosted glass tooltip pill above hovered icon
        if hovered_tooltip:
            label, tcx, tby = hovered_tooltip
            font_family = str(self.cfg.get("appearance", "font_family", "Inter"))
            cr.select_font_face(font_family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.0)
            ext = cr.text_extents(label)
            tw = ext.width + 20.0
            th = 24.0
            tx = max(6.0, min(alloc.width - tw - 6.0, tcx - tw / 2.0))
            ty = max(2.0, tby - th)
            draw_liquid_glass_pill(cr, tx, ty, tw, th, 9.0, tint_hex="#0C173B", opacity=0.72, rim_opacity=0.42, shadow_enabled=False)
            cr.set_source_rgba(0.96, 0.98, 1.0, 0.98)
            cr.move_to(tx + 10.0, ty + 16.0)
            cr.show_text(label)

        return True


class _DockIPCServer:
    def __init__(self, path: Path, dock: LiquidGlassDock) -> None:
        self.path = path
        self.dock = dock
        self._running = True
        self._sock: Optional[socket.socket] = None

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        if self.path.exists():
            try:
                self.path.unlink()
            except OSError:
                pass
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
                    action = str(cmd.get("action", "")).lower()
                    if action == "sync_show":
                        GLib.idle_add(self.dock.sync_show)
                        resp: Dict[str, Any] = {"ok": True}
                    elif action == "sync_hide":
                        GLib.idle_add(self.dock.sync_hide)
                        resp = {"ok": True}
                    elif action == "reload":
                        self.dock.cfg.load()
                        GLib.idle_add(self.dock._evaluate_visibility)
                        GLib.idle_add(self.dock.area.queue_draw)
                        resp = {"ok": True}
                    elif action == "quit":
                        GLib.idle_add(Gtk.main_quit)
                        resp = {"ok": True}
                    else:
                        resp = {"ok": False, "error": f"unknown action: {action}"}
                except Exception as exc:
                    resp = {"ok": False, "error": str(exc)}
                try:
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                except OSError:
                    pass


def main() -> int:
    cfg = ConfigManager()
    if not os.environ.get("DISPLAY"):
        logger.error("No DISPLAY set.")
        return 1
    if is_running("liquid_dock", exclude_self=True):
        return 0
    write_pid("liquid_dock")
    win = LiquidGlassDock(cfg)
    ipc = _DockIPCServer(DOCK_IPC_SOCKET_PATH, win)
    ipc.start()
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(Gtk.main_quit))
    win.show_all()
    try:
        Gtk.main()
    finally:
        ipc.stop()
        remove_pid("liquid_dock")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
