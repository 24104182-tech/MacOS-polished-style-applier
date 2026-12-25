"""Autostart helpers for optional gesture daemons alongside KaliOS Sonoma."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

AUTOSTART_DIR = Path.home() / ".config" / "autostart"
TOUCHEGG_AUTOSTART = AUTOSTART_DIR / "kalios-touchegg.desktop"


def enable_touchegg_autostart() -> Optional[Path]:
    import shutil
    if not shutil.which("touchegg"):
        return None
    AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
    TOUCHEGG_AUTOSTART.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Touchégg Client (KaliOS)\n"
        "Exec=touchegg\n"
        "Terminal=false\n"
        "OnlyShowIn=XFCE;\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )
    return TOUCHEGG_AUTOSTART


def disable_touchegg_autostart() -> bool:
    if TOUCHEGG_AUTOSTART.is_file():
        TOUCHEGG_AUTOSTART.unlink()
        return True
    return False
