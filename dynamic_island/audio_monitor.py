"""Audio volume, mute, and sink monitor supporting PipeWire (wpctl) and PulseAudio (pactl)."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass


@dataclass
class AudioStats:
    available: bool = False
    backend: str = "none"
    volume_percent: int = 0
    muted: bool = False
    output_device: str = "Unavailable"


class AudioMonitor:
    """Queries and controls system default audio output volume and mute state."""

    def __init__(self) -> None:
        self._has_wpctl = shutil.which("wpctl") is not None
        self._has_pactl = shutil.which("pactl") is not None

    @staticmethod
    def _run(args: list[str], timeout: float = 1.5) -> tuple[int, str]:
        try:
            res = subprocess.run(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=timeout,
                check=False,
            )
            return res.returncode, (res.stdout or "").strip()
        except (OSError, subprocess.SubprocessError):
            return 1, ""

    def _read_wpctl(self) -> AudioStats:
        rc, out = self._run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        if rc != 0 or not out:
            return AudioStats(available=False, backend="pipewire")
        m = re.search(r"Volume:\s*([\d.]+)", out)
        vol = int(round(float(m.group(1)) * 100)) if m else 0
        muted = "MUTED" in out.upper()
        dev = self._wpctl_sink_name()
        return AudioStats(
            available=True,
            backend="pipewire",
            volume_percent=max(0, min(150, vol)),
            muted=muted,
            output_device=dev,
        )

    def _wpctl_sink_name(self) -> str:
        rc, out = self._run(["wpctl", "inspect", "@DEFAULT_AUDIO_SINK@"])
        if rc == 0 and out:
            for key in ("node.description", "node.nick", "media.name"):
                m = re.search(rf'{key}\s*=\s*"([^"]+)"', out)
                if m:
                    return m.group(1).strip()
        return "Default Output"

    def _read_pactl(self) -> AudioStats:
        rc_v, out_v = self._run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
        rc_m, out_m = self._run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"])
        if rc_v != 0 or not out_v:
            return AudioStats(available=False, backend="pulseaudio")
        m = re.search(r"(\d+)%", out_v)
        vol = int(m.group(1)) if m else 0
        muted = rc_m == 0 and "yes" in out_m.lower()
        dev = self._pactl_sink_name()
        return AudioStats(
            available=True,
            backend="pulseaudio",
            volume_percent=max(0, min(150, vol)),
            muted=muted,
            output_device=dev,
        )

    def _pactl_sink_name(self) -> str:
        rc_def, default_sink = self._run(["pactl", "get-default-sink"])
        if rc_def != 0 or not default_sink:
            return "Default Output"
        rc_list, out = self._run(["pactl", "list", "sinks"])
        if rc_list == 0 and out:
            blocks = out.split("Sink #")
            for blk in blocks:
                if f"Name: {default_sink}" in blk:
                    m = re.search(r"Description:\s*(.+)", blk)
                    if m:
                        return m.group(1).strip()
        return default_sink.split(".")[-1].replace("-", " ").title()

    def read(self) -> AudioStats:
        if self._has_wpctl:
            st = self._read_wpctl()
            if st.available:
                return st
        if self._has_pactl:
            st = self._read_pactl()
            if st.available:
                return st
        return AudioStats(available=False, backend="none", output_device="No Audio Daemon")

    def set_volume(self, percent: int, unmute: bool = True) -> bool:
        pct = max(0, min(100, int(percent)))
        if self._has_wpctl:
            if unmute and pct > 0:
                self._run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"])
            rc, _ = self._run(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{pct / 100.0:.2f}"])
            if rc == 0:
                return True
        if self._has_pactl:
            if unmute and pct > 0:
                self._run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"])
            rc, _ = self._run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{pct}%"])
            return rc == 0
        return False

    def adjust_volume(self, delta: int) -> bool:
        current = self.read()
        if not current.available:
            return False
        return self.set_volume(current.volume_percent + delta)

    def toggle_mute(self) -> bool:
        if self._has_wpctl:
            rc, _ = self._run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
            if rc == 0:
                return True
        if self._has_pactl:
            rc, _ = self._run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
            return rc == 0
        return False
