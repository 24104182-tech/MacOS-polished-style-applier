"""Display brightness controller (brightnessctl, sysfs, and safe xrandr software fallback)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class BrightnessState:
    available: bool = False
    percent: int = 100
    backend: str = "none"  # brightnessctl, sysfs, xrandr
    output_name: str = ""


class BrightnessController:
    def __init__(self) -> None:
        self._has_bctl = shutil.which("brightnessctl") is not None
        self._bl_dir: Optional[Path] = self._find_backlight()
        self._output = self._find_primary_output()

    @staticmethod
    def _find_backlight() -> Optional[Path]:
        base = Path("/sys/class/backlight")
        if not base.is_dir():
            return None
        for entry in sorted(base.iterdir()):
            if (entry / "brightness").is_file() and (entry / "max_brightness").is_file():
                return entry
        return None

    @staticmethod
    def _find_primary_output() -> str:
        if not os.environ.get("DISPLAY") or not shutil.which("xrandr"):
            return ""
        try:
            out = subprocess.run(
                ["xrandr", "--query"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2.0,
                check=False,
            ).stdout
            first = ""
            for line in out.splitlines():
                m = re.match(r"^(\S+)\s+connected\s+(primary\s+)?", line.strip())
                if m:
                    if m.group(2):
                        return m.group(1)
                    if not first:
                        first = m.group(1)
            return first
        except (OSError, subprocess.SubprocessError):
            return ""

    def read(self) -> BrightnessState:
        if self._bl_dir is not None:
            try:
                cur = int((self._bl_dir / "brightness").read_text(encoding="utf-8").strip())
                mx = int((self._bl_dir / "max_brightness").read_text(encoding="utf-8").strip())
                if mx > 0:
                    pct = max(5, min(100, int(round((cur / mx) * 100))))
                    backend = "brightnessctl" if self._has_bctl else (
                        "sysfs" if os.access(self._bl_dir / "brightness", os.W_OK) else "xrandr"
                    )
                    return BrightnessState(available=True, percent=pct, backend=backend, output_name=self._output)
            except (OSError, ValueError):
                pass
        if self._output:
            return BrightnessState(available=True, percent=100, backend="xrandr", output_name=self._output)
        return BrightnessState(available=False)

    def set_percent(self, percent: int) -> bool:
        pct = max(15, min(100, int(percent)))
        if self._has_bctl:
            res = subprocess.run(
                ["brightnessctl", "set", f"{pct}%"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2.0,
                check=False,
            )
            if res.returncode == 0:
                return True
        if self._bl_dir is not None and os.access(self._bl_dir / "brightness", os.W_OK):
            try:
                mx = int((self._bl_dir / "max_brightness").read_text(encoding="utf-8").strip())
                target = max(1, int(round(mx * pct / 100.0)))
                (self._bl_dir / "brightness").write_text(f"{target}\n", encoding="utf-8")
                return True
            except OSError:
                pass
        if self._output and shutil.which("xrandr"):
            res = subprocess.run(
                ["xrandr", "--output", self._output, "--brightness", f"{pct / 100.0:.2f}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2.0,
                check=False,
            )
            return res.returncode == 0
        return False
