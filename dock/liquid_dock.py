"""Standalone GTK 3.0 + Cairo macOS Liquid Glass floating dock with synchronized auto-hide."""

from __future__ import annotations

import json
import logging
import math
import os
import shlex
import signal
import socket
import sys
import threading
import time
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GLib, Gtk

try:
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck  # type: ignore
except (ImportError, ValueError):
    Wnck = None

from core import PROJECT_ROOT
from core.config_manager import ConfigManager
from core.panel_sync import DOCK_IPC_SOCKET_PATH, broadcast_panel_visibility
from core.process_manager import is_running, remove_pid, resolve_app_launcher_cmd, spawn_detached, write_pid
from dock.apps import DockItem, discover_dock_items, load_icon_pixbuf
from dock.renderer import render_dock
from dynamic_island.animations import AnimationEngine, ease_out_cubic

logger = logging.getLogger("kalios.liquid_dock")

SHADOW_PAD_X = 24
SHADOW_PAD_TOP = 38
SHADOW_PAD_BOT = 18


class LiquidGlassDock(Gtk.Window):
    """Floating cobalt Liquid Glass macOS dock sitting 10px above the bottom edge."""

    BASE_ICON = 44.0
    MAX_ZOOM = 1.38
    ICON_GAP = 10.0
    DIVIDER_W = 16.0
    PAD_X = 16.0
    DOCK_H = 62.0
    BOTTOM_GAP = 10

    _IGNORED_CLASSES = frozenset({
        "kalios-liquid-dock",
        "kalios-dynamic-island",
        "kalios-control-center",
        "kalios-status-pill",
        "kalios-task-view",
        "kalios-top-bar",
    })

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.cfg = config_mgr
        self.items: List[DockItem] = discover_dock_items()
        for it in self.items:
            it.pixbuf_cache = load_icon_pixbuf(it.icon_ref, size=96)

        self._hovered_idx: int = -1
        self._mouse_x: float = -999.0
        self._hovered: bool = False
        start_hidden = str(self.cfg.get("dock", "hide_mode", "autohide")).lower() == "autohide"
        self._auto_hidden: bool = start_hidden
        self._sync_forced_show: bool = False
        self._hide_progress: float = 1.0 if start_hidden else 0.0
        self._hide_timer_id: Optional[int] = None
        self._last_input_rect: Optional[Tuple[int, int, int, int]] = None
        self._has_rgba = False
        self._wnck_screen = None
        self._wnck_active = None
        self._wnck_handlers: List[int] = []
        self._item_rects: List[Tuple[float, float, float, float, int]] = []
        self._refresh_pending_id: Optional[int] = None

        self.anim = AnimationEngine(
            enabled=bool(self.cfg.get("dynamic_island", "animations_enabled", True)),
            speed=float(self.cfg.get("dynamic_island", "animation_speed", 1.0)),
            fps=60,
        )
        self._apply_dock_prefs()
        self._setup_window()
        self._setup_wnck()
        self._update_geometry()

    def _apply_dock_prefs(self) -> None:
        icon_sz = float(self.cfg.get("dock", "icon_size", 44))
        self.BASE_ICON = max(32.0, min(64.0, icon_sz))
        self.DOCK_H = self.BASE_ICON + 18.0
        zoom_on = bool(self.cfg.get("dock", "zoom_enabled", True))
        zoom_pct = float(self.cfg.get("dock", "zoom_percent", 138))
        self.MAX_ZOOM = max(1.0, zoom_pct / 100.0) if zoom_on else 1.0
        self.anim.enabled = bool(self.cfg.get("dynamic_island", "animations_enabled", True))
        self.anim.speed = float(self.cfg.get("dynamic_island", "animation_speed", 1.0))

    def reload_config(self) -> None:
        """Reload dock preferences live on the GTK main thread."""
        self.cfg.load()
        self._apply_dock_prefs()
        self._update_geometry()
        self._evaluate_visibility()
        self.area.queue_draw()

    def _setup_window(self) -> None:
        self.set_title("KaliOS Liquid Dock")
        self.set_role("kalios-liquid-dock")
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
        except (AttributeError, TypeError, GLib.Error) as exc:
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
                except (TypeError, AttributeError):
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
            except (TypeError, AttributeError) as exc:
                logger.debug("Wnck signal bind failed: %s", exc)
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
            ww, _ = self.get_size()
            _, my, _, mh = self._target_monitor()
            bottom_edge = my + mh
            if self._hide_progress >= 0.9:
                return (wx + 12) <= px <= (wx + ww - 12) and (bottom_edge - 12) <= py <= bottom_edge
            return (wx - 4) <= px <= (wx + ww + 4) and (wy + SHADOW_PAD_TOP - 28) <= py <= bottom_edge
        except (AttributeError, TypeError, ValueError) as exc:
            logger.debug("Pointer hit-test failed: %s", exc)
            return False

    def _should_auto_hide(self) -> bool:
        hide_mode = str(self.cfg.get("dock", "hide_mode", "autohide")).lower()
        if hide_mode == "none":
            return False
        if hide_mode == "autohide":
            return True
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
            _wx, wy, _ww, wh = win.get_geometry()
            _, my, _, mh = self._target_monitor()
            if (wy + wh) > (my + mh - self.DOCK_H - self.BOTTOM_GAP - 6):
                return True
        except (AttributeError, TypeError, ValueError) as exc:
            logger.debug("Dock overlap geometry check failed: %s", exc)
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
        self.anim.animate("dock_hide", self._hide_progress, target, 0.22, self._on_hide_step, easing=ease_out_cubic)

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
        except (AttributeError, TypeError, cairo.Error) as exc:
            logger.debug("Dock input shape mask failed: %s", exc)

    def _on_enter(self, _w, _ev) -> bool:
        self._hovered = True
        self._cancel_hide_timer()
        if self._auto_hidden:
            self._set_hidden(False)
        broadcast_panel_visibility(True, source="liquid_dock")
        return False

    def _on_leave(self, _w, _ev) -> bool:
        self._hovered = False
        self._hovered_idx = -1
        self._mouse_x = -999.0
        for it in self.items:
            it.scale = 1.0
        self.area.queue_draw()
        broadcast_panel_visibility(False, source="liquid_dock")
        self._schedule_hide()
        return False

    def _on_motion(self, _w, ev) -> bool:
        self._mouse_x = ev.x
        best = -1
        best_dist = 1e9
        for x, _y, w, _h, idx in self._item_rects:
            cx = x + w / 2.0
            d = abs(ev.x - cx)
            if d < best_dist and d <= w * 0.8:
                best_dist = d
                best = idx
        self._hovered_idx = best
        for x, _y, w, _h, idx in self._item_rects:
            cx = x + w / 2.0
            dist = abs(ev.x - cx)
            if dist < 92.0 and not self._auto_hidden and self.MAX_ZOOM > 1.0:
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
            amp = 14.0 * max(0.0, 1.0 - elapsed / 2.0)
            item.bounce_offset = -abs(math.sin(elapsed * math.pi * 2.6)) * amp
            self.area.queue_draw()
            return True

        GLib.timeout_add(24, _tick)

    def _launch_item(self, item: DockItem) -> None:
        if item.running and self._wnck_screen is not None and not item.is_special:
            for w in self._wnck_screen.get_windows() or []:
                cls = (w.get_class_group_name() or "").lower()
                title = (w.get_name() or "").lower()
                if any(h in cls or h in title for h in item.wm_hints):
                    try:
                        w.activate(int(time.time()))
                        return
                    except (AttributeError, TypeError, GLib.Error) as exc:
                        logger.debug("Window activate failed for %s: %s", item.name, exc)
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
        except (OSError, ValueError) as exc:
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
            except (AttributeError, TypeError, GLib.Error) as exc:
                logger.debug("Show desktop toggle failed: %s", exc)

    def _on_draw(self, _widget, cr: cairo.Context) -> bool:
        alloc = self.area.get_allocation()
        render_dock(
            cr=cr,
            alloc_w=alloc.width,
            alloc_h=alloc.height,
            items=self.items,
            dock_w=self._compute_dock_width(),
            dock_h=self.DOCK_H,
            base_icon=self.BASE_ICON,
            icon_gap=self.ICON_GAP,
            divider_w=self.DIVIDER_W,
            pad_x=self.PAD_X,
            bottom_gap=self.BOTTOM_GAP,
            shadow_pad_top=SHADOW_PAD_TOP,
            shadow_pad_bot=SHADOW_PAD_BOT,
            hide_progress=self._hide_progress,
            hovered_idx=self._hovered_idx,
            has_rgba=self._has_rgba,
            tint=str(self.cfg.get("dynamic_island", "glass_tint", "#14265E")),
            rim=str(self.cfg.get("appearance", "rim_color", "#DCE8FF")),
            font_family=str(self.cfg.get("appearance", "font_family", "Inter")),
            sync_input_shape=self._sync_input_shape,
            item_rects_out=self._item_rects,
        )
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
                        GLib.idle_add(self.dock.reload_config)
                        resp = {"ok": True}
                    elif action == "quit":
                        GLib.idle_add(Gtk.main_quit)
                        resp = {"ok": True}
                    else:
                        resp = {"ok": False, "error": f"unknown action: {action}"}
                except (json.JSONDecodeError, ValueError, TypeError, OSError) as exc:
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
