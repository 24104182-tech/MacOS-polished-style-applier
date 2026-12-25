"""Audio controller extending dynamic_island.audio_monitor with input listing."""

from __future__ import annotations

import shutil
import subprocess
from typing import List

from dynamic_island.audio_monitor import AudioMonitor, AudioStats


class AudioController(AudioMonitor):
    def list_inputs(self) -> List[str]:
        if not shutil.which("pactl"):
            return []
        try:
            out = subprocess.run(
                ["pactl", "list", "short", "sources"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2.0,
                check=False,
            ).stdout
            return [line.split("\t")[1] for line in out.splitlines() if "\t" in line and ".monitor" not in line]
        except (OSError, subprocess.SubprocessError):
            return []


__all__ = ["AudioController", "AudioStats"]
