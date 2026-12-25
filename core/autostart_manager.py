"""User-level XDG autostart desktop entry manager."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from core import PROJECT_ROOT

AUTOSTART_DIR = Path.home() / ".config" / "autostart"
DESKTOP_FILE_NAME = "kalios-sonoma.desktop"


def autostart_path() -> Path:
    return AUTOSTART_DIR / DESKTOP_FILE_NAME


def is_autostart_enabled() -> bool:
    path = autostart_path()
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="ignore")
    for line in text.splitlines():
        if line.strip().lower() == "hidden=true":
            return False
        if line.strip().lower() == "x-gnome-autostart-enabled=false":
            return False
    return True


def build_desktop_entry(project_root: Path = PROJECT_ROOT) -> str:
    start_script = project_root / "scripts" / "start.sh"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=KaliOS Sonoma Edition\n"
        "Comment=Floating Dynamic Island and macOS Sonoma-inspired XFCE experience\n"
        f"Exec={start_script}\n"
        "Icon=preferences-desktop-theme\n"
        "Terminal=false\n"
        "Categories=Utility;DesktopSettings;\n"
        "OnlyShowIn=XFCE;\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-GNOME-Autostart-Delay=2\n"
        "Hidden=false\n"
    )


def enable_autostart(project_root: Path = PROJECT_ROOT) -> Path:
    AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
    target = autostart_path()
    target.write_text(build_desktop_entry(project_root), encoding="utf-8")
    return target


def disable_autostart() -> bool:
    target = autostart_path()
    if target.is_file():
        target.unlink()
        return True
    return False


def status() -> Dict[str, object]:
    target = autostart_path()
    return {
        "enabled": is_autostart_enabled(),
        "path": str(target),
        "exists": target.is_file(),
    }
