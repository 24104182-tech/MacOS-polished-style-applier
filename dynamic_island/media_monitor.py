"""MPRIS2 media player monitor and controller via D-Bus (with playerctl fallback)."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

try:
    import dbus  # type: ignore
except ImportError:
    dbus = None


@dataclass
class MediaInfo:
    available: bool = False
    player_name: str = ""
    bus_name: str = ""
    status: str = "Stopped"  # Playing, Paused, Stopped
    title: str = ""
    artist: str = ""
    album: str = ""
    art_url: str = ""
    can_control: bool = False


class MediaMonitor:
    """Reads active MPRIS2 media metadata and dispatches PlayPause/Next/Previous."""

    MPRIS_PREFIX = "org.mpris.MediaPlayer2."
    MPRIS_PATH = "/org/mpris/MediaPlayer2"
    PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"
    PROPS_IFACE = "org.freedesktop.DBus.Properties"

    def __init__(self) -> None:
        self._has_playerctl = shutil.which("playerctl") is not None
        self._bus = None
        self._last_bus_name = ""

    def _get_bus(self):
        if dbus is None:
            return None
        if self._bus is not None:
            return self._bus
        try:
            self._bus = dbus.SessionBus()
            return self._bus
        except (dbus.DBusException, OSError):
            return None

    def _read_dbus(self) -> Optional[MediaInfo]:
        bus = self._get_bus()
        if bus is None:
            return None
        try:
            names = [
                str(n) for n in bus.list_names() if str(n).startswith(self.MPRIS_PREFIX)
            ]
        except (dbus.DBusException, OSError):
            return None
        if not names:
            self._last_bus_name = ""
            return MediaInfo(available=False)

        best: Optional[MediaInfo] = None
        for name in names:
            try:
                proxy = bus.get_object(name, self.MPRIS_PATH)
                props = dbus.Interface(proxy, self.PROPS_IFACE)
                status = str(props.Get(self.PLAYER_IFACE, "PlaybackStatus"))
                meta = props.Get(self.PLAYER_IFACE, "Metadata")
                title = str(meta.get("xesam:title", "") or "")
                artists_raw = meta.get("xesam:artist", [])
                if isinstance(artists_raw, (list, tuple)):
                    artist = ", ".join(str(a) for a in artists_raw if str(a))
                else:
                    artist = str(artists_raw or "")
                album = str(meta.get("xesam:album", "") or "")
                art_url = str(meta.get("mpris:artUrl", "") or "")
                info = MediaInfo(
                    available=True,
                    player_name=name.replace(self.MPRIS_PREFIX, "").split(".")[0].capitalize(),
                    bus_name=name,
                    status=status,
                    title=title,
                    artist=artist,
                    album=album,
                    art_url=art_url,
                    can_control=True,
                )
                if status == "Playing":
                    self._last_bus_name = name
                    return info
                if best is None or (best.status != "Paused" and status == "Paused"):
                    best = info
            except (dbus.DBusException, KeyError, TypeError, ValueError):
                continue

        if best is not None:
            self._last_bus_name = best.bus_name
            return best
        return MediaInfo(available=False)

    def _read_playerctl(self) -> Optional[MediaInfo]:
        if not self._has_playerctl:
            return None
        try:
            res = subprocess.run(
                [
                    "playerctl",
                    "metadata",
                    "--format",
                    "{{status}}\t{{playerName}}\t{{title}}\t{{artist}}\t{{album}}\t{{mpris:artUrl}}",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.5,
                check=False,
            )
            if res.returncode != 0 or not res.stdout.strip():
                return MediaInfo(available=False)
            parts = res.stdout.strip().split("\t")
            while len(parts) < 6:
                parts.append("")
            return MediaInfo(
                available=True,
                status=parts[0] or "Stopped",
                player_name=(parts[1] or "Player").capitalize(),
                title=parts[2],
                artist=parts[3],
                album=parts[4],
                art_url=parts[5],
                can_control=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None

    def read(self) -> MediaInfo:
        info = self._read_dbus()
        if info is not None and info.available:
            return info
        pc = self._read_playerctl()
        if pc is not None and pc.available:
            return pc
        return MediaInfo(available=False)

    def _send_action(self, method: str, playerctl_cmd: str) -> bool:
        bus = self._get_bus()
        if bus is not None and self._last_bus_name:
            try:
                proxy = bus.get_object(self._last_bus_name, self.MPRIS_PATH)
                iface = dbus.Interface(proxy, self.PLAYER_IFACE)
                getattr(iface, method)()
                return True
            except (dbus.DBusException, AttributeError, OSError):
                pass
        if self._has_playerctl:
            try:
                res = subprocess.run(
                    ["playerctl", playerctl_cmd],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                    check=False,
                )
                return res.returncode == 0
            except (OSError, subprocess.SubprocessError):
                pass
        return False

    def play_pause(self) -> bool:
        return self._send_action("PlayPause", "play-pause")

    def next_track(self) -> bool:
        return self._send_action("Next", "next")

    def previous_track(self) -> bool:
        return self._send_action("Previous", "previous")
