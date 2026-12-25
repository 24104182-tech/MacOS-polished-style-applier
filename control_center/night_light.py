"""Night Light warm color temperature controller (xgamma, sct, redshift, gammastep)."""

from __future__ import annotations

import os
import shutil
import subprocess


class NightLightController:
    def __init__(self) -> None:
        self._enabled = False
        self._backend = self._detect_backend()

    @staticmethod
    def _detect_backend() -> str:
        for tool in ("sct", "gammastep", "redshift", "xgamma"):
            if shutil.which(tool):
                return tool
        return "none"

    @property
    def backend(self) -> str:
        return self._backend

    @property
    def available(self) -> bool:
        return self._backend != "none" and bool(os.environ.get("DISPLAY"))

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, on: bool) -> bool:
        if not self.available:
            return False
        try:
            if self._backend == "xgamma":
                args = (
                    ["xgamma", "-rgamma", "1.0", "-ggamma", "0.86", "-bgamma", "0.68"]
                    if on
                    else ["xgamma", "-gamma", "1.0"]
                )
            elif self._backend == "sct":
                args = ["sct", "3800" if on else "6500"]
            elif self._backend == "redshift":
                args = ["redshift", "-P", "-O", "3800" if on else "6500"]
            else:
                args = ["gammastep", "-P", "-O", "3800" if on else "6500"]
            res = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3.0, check=False)
            if res.returncode == 0:
                self._enabled = on
                return True
        except (OSError, subprocess.SubprocessError):
            pass
        return False

    def toggle(self) -> bool:
        return self.set_enabled(not self._enabled)
