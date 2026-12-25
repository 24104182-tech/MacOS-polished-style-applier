"""Safe NetworkManager / Airplane Mode helper (never kills networking services)."""

from __future__ import annotations

import shutil
import subprocess


def is_airplane_mode() -> bool:
    if not shutil.which("nmcli"):
        return False
    try:
        out = subprocess.run(
            ["nmcli", "radio", "all"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
            check=False,
        ).stdout.lower()
        lines = [ln for ln in out.splitlines()[1:] if ln.strip()]
        return bool(lines) and all("disabled" in ln for ln in lines)
    except (OSError, subprocess.SubprocessError):
        return False


def set_airplane_mode(enabled: bool) -> bool:
    if not shutil.which("nmcli"):
        return False
    state = "off" if enabled else "on"
    try:
        res = subprocess.run(
            ["nmcli", "radio", "all", state],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3.0,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
