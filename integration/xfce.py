"""XFCE keyboard shortcut bindings for Task View, Show Desktop, Control Center, and Desktops."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Tuple

from core import PROJECT_ROOT


def build_shortcut_map() -> Dict[str, str]:
    py = sys.executable
    gm = f"{PROJECT_ROOT}"
    return {
        "/commands/custom/<Super>Tab": f"env PYTHONPATH={gm} {py} -m gestures.gesture_manager --action task-view",
        "/commands/custom/<Super>d": f"env PYTHONPATH={gm} {py} -m gestures.gesture_manager --action show-desktop",
        "/commands/custom/<Super>a": f"env PYTHONPATH={gm} {py} -m gestures.gesture_manager --action control-center",
        "/commands/custom/<Control><Alt>Right": f"env PYTHONPATH={gm} {py} -m gestures.gesture_manager --action next-desktop",
        "/commands/custom/<Control><Alt>Left": f"env PYTHONPATH={gm} {py} -m gestures.gesture_manager --action prev-desktop",
    }


def apply_xfce_shortcuts() -> Tuple[bool, str]:
    if not os.environ.get("DISPLAY") or not shutil.which("xfconf-query"):
        return False, "No active XFCE DISPLAY; skipped shortcut bindings."
    ok = 0
    shortcuts = build_shortcut_map()
    for prop, cmd in shortcuts.items():
        try:
            res = subprocess.run(
                ["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", prop, "-n", "-t", "string", "-s", cmd],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2.0,
                check=False,
            )
            if res.returncode == 0:
                ok += 1
        except (OSError, subprocess.SubprocessError):
            pass
    return ok > 0, f"Bound {ok}/{len(shortcuts)} XFCE shortcuts (Super+Tab, Super+D, Super+A, Ctrl+Alt+Left/Right)"
