"""Full-screen glassmorphic Task View window overview (GTK 3.0)."""

from __future__ import annotations

import logging
import threading
import warnings
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from core.config_manager import ConfigManager
from task_view.desktop_manager import DesktopInfo, list_desktops, move_window_to_desktop, switch_desktop
from task_view.window_manager import WindowEntry, close_window, focus_window, list_windows
from task_view.window_preview import PreviewCache

logger = logging.getLogger("kalios.task_view")


class TaskViewWindow(Gtk.Window):
    """Windows 11 / Mission Control-inspired glassmorphic full-screen overview."""

    def __init__(self, config_mgr: ConfigManager, on_close: Optional[Callable[[], None]] = None) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.cfg = config_mgr
        self._on_close = on_close
        self._previews = PreviewCache(ttl_s=float(cfg_get := self.cfg.get("task_view", "preview_refresh_s", 4.0)))
        self._desktops: List[DesktopInfo] = []
        self._windows: List[WindowEntry] = []
        self._filtered: List[WindowEntry] = []
        self._card_widgets: List[Gtk.Widget] = []
        self._preview_boxes: Dict[int, Tuple[Gtk.Box, int, int]] = {}
        self._refresh_gen = 0
        self._refresh_worker_active = False
        self._selected_idx = 0
        self._ws_filter: Optional[int] = None  # None = all desktops
        self._app_filter: Optional[str] = None  # App Exposé class filter (None = all apps)

        self._setup_window()
        self._build_ui()
        # Non-blocking initial layout using cached previews only.
        self.refresh(async_previews=False)

    def _setup_window(self) -> None:
        self.set_name("kalios-task-view")
        self.set_title("KaliOS Task View")
        self.set_role("kalios-task-view")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            self.set_wmclass("kalios-task-view", "KaliOS-Task-View")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.stick()
        self.set_app_paintable(True)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)

        css_path = Path(__file__).parent / "styles.css"
        css = Gtk.CssProvider()
        if css_path.is_file():
            css.load_from_path(str(css_path))
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.connect("key-press-event", self._on_key_press)
        self.connect("realize", lambda *_: self._fit_monitor())
        self.connect("destroy", lambda *_: self._cancel_async_refresh())
        self.fullscreen()

    def _fit_monitor(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        mon = display.get_primary_monitor() or (display.get_monitor(0) if display.get_n_monitors() > 0 else None)
        if mon is not None:
            g = mon.get_geometry()
            self.move(g.x, g.y)
            self.resize(g.width, g.height)

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        hdr.get_style_context().add_class("tv-header")
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label="Task View", xalign=0.0)
        title.get_style_context().add_class("tv-title")
        self._subtitle = Gtk.Label(label="All open windows & virtual desktops", xalign=0.0)
        self._subtitle.get_style_context().add_class("tv-subtitle")
        tbox.pack_start(title, False, False, 0)
        tbox.pack_start(self._subtitle, False, False, 0)
        hdr.pack_start(tbox, True, True, 0)

        self._search = Gtk.SearchEntry()
        self._search.set_placeholder_text("Search windows (Ctrl+F)…")
        self._search.get_style_context().add_class("tv-search")
        self._search.connect("search-changed", self._on_search_changed)
        hdr.pack_end(self._search, False, False, 0)

        close_all = Gtk.Button(label="✕")
        close_all.get_style_context().add_class("tv-desktop-btn")
        close_all.connect("clicked", lambda *_: self.close_overview())
        hdr.pack_end(close_all, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        # Virtual Desktop Strip
        self._desktop_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self._desktop_box.get_style_context().add_class("tv-desktop-strip")
        root.pack_start(self._desktop_box, False, False, 0)

        # Scrolled Window Cards Grid
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._flow = Gtk.FlowBox()
        self._flow.set_valign(Gtk.Align.START)
        self._flow.set_halign(Gtk.Align.CENTER)
        self._flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._flow.set_homogeneous(True)
        spacing = int(self.cfg.get("task_view", "grid_spacing", 18))
        self._flow.set_column_spacing(spacing)
        self._flow.set_row_spacing(spacing)
        self._flow.set_margin_start(32)
        self._flow.set_margin_end(32)
        self._flow.set_margin_top(10)
        self._flow.set_margin_bottom(10)
        sc.add(self._flow)
        root.pack_start(sc, True, True, 0)

        # Footer keyboard hint
        hint = Gtk.Label(
            label="Arrow Keys: Navigate   •   Enter: Switch   •   Delete: Close Window   •   Ctrl+F: Search   •   Esc: Dismiss",
            xalign=0.5,
        )
        hint.get_style_context().add_class("tv-hint")
        root.pack_end(hint, False, False, 0)

    def _cancel_async_refresh(self) -> None:
        self._refresh_gen += 1
        self._preview_boxes.clear()

    def refresh(self, async_previews: bool = True) -> None:
        self._refresh_gen += 1
        gen = self._refresh_gen
        self._desktops = list_desktops()
        self._windows = list_windows(workspace_filter=self._ws_filter)
        self._previews.cleanup_stale({w.xid for w in self._windows})
        self._rebuild_desktops()
        self._apply_filter()
        if async_previews:
            self._schedule_preview_refresh(gen)

    def _schedule_preview_refresh(self, gen: int) -> None:
        card_w = int(self.cfg.get("task_view", "card_width", 280))
        prev_h = int(round(card_w * 0.56))
        jobs = [
            (w.xid, card_w - 20, prev_h, w.minimized)
            for w in self._filtered
            if self._previews.is_stale(w.xid, w.minimized)
        ]
        if not jobs or self._refresh_worker_active:
            return
        self._refresh_worker_active = True

        def _worker() -> None:
            try:
                for xid, pw, ph, minimized in jobs:
                    if gen != self._refresh_gen:
                        return
                    try:
                        path = self._previews.get_preview(xid, pw, ph, minimized)
                    except Exception as exc:
                        logger.debug("Preview capture failed for %#x: %s", xid, exc)
                        path = None
                    if path is not None and gen == self._refresh_gen:
                        GLib.idle_add(self._apply_preview_update, gen, xid, path, pw, ph)
            finally:
                GLib.idle_add(self._mark_worker_done, gen)

        threading.Thread(target=_worker, daemon=True, name="tv-preview-refresh").start()

    def _mark_worker_done(self, gen: int) -> bool:
        self._refresh_worker_active = False
        # If a newer refresh generation arrived while this worker ran, kick it off once.
        if gen != self._refresh_gen and self.get_visible():
            self._schedule_preview_refresh(self._refresh_gen)
        return False

    def _apply_preview_update(self, gen: int, xid: int, path: Path, pw: int, ph: int) -> bool:
        if gen != self._refresh_gen or not self.get_visible():
            return False
        slot = self._preview_boxes.get(xid)
        if slot is None:
            return False
        pbox, box_w, box_h = slot
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), max(16, box_w - 4), max(16, box_h - 6), True)
            for child in pbox.get_children():
                pbox.remove(child)
            img = Gtk.Image.new_from_pixbuf(pb)
            pbox.pack_start(img, True, True, 0)
            pbox.show_all()
        except (GLib.Error, OSError, ValueError) as exc:
            logger.debug("Failed applying preview for %#x: %s", xid, exc)
        return False

    def set_expose_for_active(self) -> None:
        """Filter Task View to windows sharing the currently focused application's class."""
        try:
            gi.require_version("Wnck", "3.0")
            from gi.repository import Wnck  # type: ignore
            scr = Wnck.Screen.get_default()
            win = scr.get_active_window() if scr else None
            cls = (win.get_class_group_name() or "").strip() if win else ""
            if cls and cls.lower() not in ("kalios-task-view", "xfdesktop"):
                self._app_filter = cls
                self._ws_filter = None
            else:
                self._app_filter = None
        except (ImportError, ValueError, AttributeError) as exc:
            logger.debug("App Exposé active-window lookup failed: %s", exc)
            self._app_filter = None

    def _toggle_app_expose(self) -> None:
        if self._app_filter:
            self._app_filter = None
        else:
            self.set_expose_for_active()
        self.refresh()

    def _rebuild_desktops(self) -> None:
        for child in self._desktop_box.get_children():
            self._desktop_box.remove(child)

        if not bool(self.cfg.get("task_view", "show_desktops", True)):
            self._desktop_box.hide()
            return
        self._desktop_box.show()

        all_btn = Gtk.Button(label=f"All Desktops ({len(list_windows())})")
        all_btn.get_style_context().add_class("tv-desktop-btn")
        if self._ws_filter is None and not self._app_filter:
            all_btn.get_style_context().add_class("active")
        all_btn.connect("clicked", lambda *_: self._set_ws_filter(None))
        self._desktop_box.pack_start(all_btn, False, False, 0)

        exp_lbl = f"Exposé: {self._app_filter}" if self._app_filter else "App Exposé"
        exp_btn = Gtk.Button(label=exp_lbl)
        exp_btn.get_style_context().add_class("tv-desktop-btn")
        if self._app_filter:
            exp_btn.get_style_context().add_class("active")
        exp_btn.connect("clicked", lambda *_: self._toggle_app_expose())
        self._desktop_box.pack_start(exp_btn, False, False, 0)

        for d in self._desktops:
            btn = Gtk.Button(label=f"{d.name} ({d.window_count})")
            btn.get_style_context().add_class("tv-desktop-btn")
            if self._ws_filter == d.index or (self._ws_filter is None and d.active):
                btn.get_style_context().add_class("active")
            btn.connect("clicked", lambda _b, idx=d.index: self._on_desktop_click(idx))
            self._desktop_box.pack_start(btn, False, False, 0)
        self._desktop_box.show_all()

    def _set_ws_filter(self, idx: Optional[int]) -> None:
        self._ws_filter = idx
        self._app_filter = None
        self.refresh()

    def _on_desktop_click(self, idx: int) -> None:
        if self._ws_filter == idx:
            switch_desktop(idx)
            self.close_overview()
        else:
            self._ws_filter = idx
            self.refresh()

    def _on_search_changed(self, _entry) -> None:
        self._apply_filter()

    def _apply_filter(self) -> None:
        q = (self._search.get_text() or "").strip().lower()
        base = self._windows
        if self._app_filter:
            af = self._app_filter.lower()
            base = [w for w in base if af in w.class_name.lower() or af in w.app_name.lower()]
        if not q:
            self._filtered = list(base)
        else:
            self._filtered = [
                w for w in base
                if q in w.title.lower() or q in w.app_name.lower() or q in w.class_name.lower()
            ]
        self._selected_idx = 0 if self._filtered else -1
        mode_tag = f" • Exposé ({self._app_filter})" if self._app_filter else ""
        self._subtitle.set_text(f"{len(self._filtered)} open window(s) across {len(self._desktops) or 1} desktop(s){mode_tag}")
        self._rebuild_cards()

    def _rebuild_cards(self) -> None:
        for child in self._flow.get_children():
            self._flow.remove(child)
        self._card_widgets.clear()
        self._preview_boxes.clear()

        card_w = int(self.cfg.get("task_view", "card_width", 280))
        prev_h = int(round(card_w * 0.56))

        if not self._filtered:
            empty = Gtk.Label(label="No matching open windows")
            empty.get_style_context().add_class("tv-subtitle")
            empty.set_margin_top(60)
            self._flow.add(empty)
            self._flow.show_all()
            return

        for idx, entry in enumerate(self._filtered):
            ev_box = Gtk.EventBox()
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class("tv-card")
            if idx == self._selected_idx:
                card.get_style_context().add_class("selected")
            card.set_size_request(card_w, prev_h + 56)

            # Card header: icon + title/app + close button
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            icon_img = self._make_app_icon(entry, 22)
            top.pack_start(icon_img, False, False, 0)

            meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            tl = Gtk.Label(label=entry.title, xalign=0.0)
            tl.set_ellipsize(3)  # PANGO_ELLIPSIZE_END
            tl.set_max_width_chars(24)
            tl.get_style_context().add_class("tv-card-title")
            ws_tag = f"Desktop {entry.workspace_index + 1}" if entry.workspace_index >= 0 else "All"
            al = Gtk.Label(label=f"{entry.app_name}  •  {ws_tag}{'  •  Minimized' if entry.minimized else ''}", xalign=0.0)
            al.set_ellipsize(3)
            al.get_style_context().add_class("tv-card-app")
            meta.pack_start(tl, False, False, 0)
            meta.pack_start(al, False, False, 0)
            top.pack_start(meta, True, True, 0)

            cb = Gtk.Button(label="✕")
            cb.get_style_context().add_class("tv-close-btn")
            cb.set_tooltip_text("Close window")
            cb.connect("clicked", lambda _b, e=entry: self._confirm_and_close(e))
            top.pack_end(cb, False, False, 0)
            card.pack_start(top, False, False, 0)

            # Preview area: instant cached thumbnail or crisp fallback icon (never blocks open!)
            pbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            pbox.get_style_context().add_class("tv-preview-box")
            pbox.set_size_request(card_w - 20, prev_h)
            prev_path = self._previews.get_cached(entry.xid)
            if prev_path is not None:
                try:
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(prev_path), card_w - 24, prev_h - 6, True)
                    img = Gtk.Image.new_from_pixbuf(pb)
                    pbox.pack_start(img, True, True, 0)
                except (GLib.Error, OSError, ValueError):
                    pbox.pack_start(self._make_app_icon(entry, 56), True, True, 0)
            else:
                pbox.pack_start(self._make_app_icon(entry, 56), True, True, 0)
            self._preview_boxes[entry.xid] = (pbox, card_w - 20, prev_h)
            card.pack_start(pbox, True, True, 0)

            # Move-to-desktop quick action via right click or click to focus
            ev_box.add(card)
            ev_box.connect("button-press-event", lambda _w, ev, e=entry: self._on_card_click(ev, e))
            self._card_widgets.append(card)
            self._flow.add(ev_box)

        self._flow.show_all()

    @staticmethod
    def _make_app_icon(entry: WindowEntry, size: int) -> Gtk.Image:
        # Try Wnck icon first for crisp app accuracy.
        try:
            w = entry.wnck_window
            if w is not None:
                pb = w.get_icon() if size <= 28 else w.get_mini_icon()
                if pb is not None:
                    scaled = pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
                    if scaled is not None:
                        return Gtk.Image.new_from_pixbuf(scaled)
        except (GLib.Error, AttributeError, TypeError, ValueError):
            pass
        img = Gtk.Image.new_from_icon_name(entry.class_name.lower() or "application-x-executable", Gtk.IconSize.DIALOG)
        img.set_pixel_size(size)
        return img

    def _on_card_click(self, ev, entry: WindowEntry) -> bool:
        if ev.button == 1:
            focus_window(entry.xid)
            self.close_overview()
            return True
        if ev.button == 3 and len(self._desktops) > 1:
            menu = Gtk.Menu()
            for d in self._desktops:
                mi = Gtk.MenuItem(label=f"Move to {d.name}")
                mi.connect("activate", lambda _m, xid=entry.xid, di=d.index: (move_window_to_desktop(xid, di), self.refresh()))
                menu.append(mi)
            menu.show_all()
            menu.popup_at_pointer(ev)
            return True
        return False

    def _confirm_and_close(self, entry: WindowEntry) -> None:
        dlg = Gtk.MessageDialog(
            parent=self,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"Close “{entry.title}”?",
        )
        dlg.format_secondary_text(f"Application: {entry.app_name}")
        resp = dlg.run()
        dlg.destroy()
        if resp == Gtk.ResponseType.YES:
            close_window(entry.xid)
            GLib.timeout_add(180, lambda: (self.refresh(), False)[1])

    def _update_selection(self, new_idx: int) -> None:
        if not self._filtered:
            return
        new_idx = max(0, min(len(self._filtered) - 1, new_idx))
        if 0 <= self._selected_idx < len(self._card_widgets):
            self._card_widgets[self._selected_idx].get_style_context().remove_class("selected")
        self._selected_idx = new_idx
        self._card_widgets[self._selected_idx].get_style_context().add_class("selected")

    def _on_key_press(self, _w, ev) -> bool:
        if ev.keyval == Gdk.KEY_Escape:
            self.close_overview()
            return True
        if (ev.state & Gdk.ModifierType.CONTROL_MASK) and ev.keyval in (Gdk.KEY_f, Gdk.KEY_F):
            self._search.grab_focus()
            return True
        if ev.keyval in (Gdk.KEY_Right, Gdk.KEY_Tab):
            self._update_selection(self._selected_idx + 1)
            return True
        if ev.keyval == Gdk.KEY_Left:
            self._update_selection(self._selected_idx - 1)
            return True
        if ev.keyval == Gdk.KEY_Down:
            self._update_selection(self._selected_idx + 3)
            return True
        if ev.keyval == Gdk.KEY_Up:
            self._update_selection(self._selected_idx - 3)
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and 0 <= self._selected_idx < len(self._filtered):
            focus_window(self._filtered[self._selected_idx].xid)
            self.close_overview()
            return True
        if ev.keyval == Gdk.KEY_Delete and 0 <= self._selected_idx < len(self._filtered):
            self._confirm_and_close(self._filtered[self._selected_idx])
            return True
        return False

    def close_overview(self) -> None:
        self._cancel_async_refresh()
        self.hide()
        if self._on_close:
            self._on_close()
