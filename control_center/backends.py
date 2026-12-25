"""System backend helpers for Control Center (DND, audio sinks, local icons & album art)."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import List, Tuple
from urllib.parse import unquote

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk

logger = logging.getLogger("kalios.control_center.backends")


def is_dnd_enabled() -> bool:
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
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("DND query failed: %s", exc)
        return False


def set_dnd_enabled(enabled: bool) -> bool:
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
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("DND toggle failed: %s", exc)
        return False


def list_audio_sinks() -> List[Tuple[str, str, bool]]:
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
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Audio sink listing failed: %s", exc)
        return []


def set_default_sink(name: str) -> bool:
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
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Setting default audio sink %s failed: %s", name, exc)
        return False


def load_icon_image(icon_name: str, size: int = 26) -> Gtk.Image:
    theme = Gtk.IconTheme.get_default()
    if theme:
        for cand in (icon_name, icon_name.lower(), "application-x-executable"):
            try:
                if theme.has_icon(cand):
                    pb = theme.load_icon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
                    if pb:
                        return Gtk.Image.new_from_pixbuf(pb)
            except (GLib.Error, ValueError, TypeError) as exc:
                logger.debug("Icon lookup failed for %s: %s", cand, exc)
                continue
    return Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.LARGE_TOOLBAR)


def load_local_album_art(art_url: str, size: int = 44) -> GdkPixbuf.Pixbuf | None:
    """Load strictly local file:// MPRIS album art; never perform remote HTTP fetches."""
    if not art_url or not art_url.startswith("file://"):
        return None
    fp = Path(unquote(art_url[7:]))
    if not fp.is_file():
        return None
    try:
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(fp), size, size, True)
    except (GLib.Error, OSError, ValueError) as exc:
        logger.debug("Failed loading local album art %s: %s", fp, exc)
        return None
