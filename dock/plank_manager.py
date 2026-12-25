"""Safe Plank dock backup, theme installation, configuration, and restore helper."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core import BACKUP_DIR, PROJECT_ROOT

logger = logging.getLogger(__name__)

PLANK_THEMES_DIR = Path.home() / ".local" / "share" / "plank" / "themes"
PLANK_LAUNCHERS_DIR = Path.home() / ".config" / "plank" / "dock1" / "launchers"
PLANK_DCONF_PATH = "/net/launchpad/plank/docks/dock1/"

DEFAULT_APP_CANDIDATES = [
    ("thunar.desktop", "Files"),
    ("qterminal.desktop", "Terminal"),
    ("xfce4-terminal-emulator.desktop", "Terminal"),
    ("firefox-esr.desktop", "Browser"),
    ("chromium.desktop", "Browser"),
    ("kali-burpsuite.desktop", "Burp Suite"),
    ("kali-wireshark.desktop", "Wireshark"),
    ("xfce4-settings-editor.desktop", "Settings"),
]


def is_plank_installed() -> bool:
    return shutil.which("plank") is not None


def backup_plank_config() -> Optional[Path]:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_dir = BACKUP_DIR / f"plank_{ts}"
    bak_dir.mkdir(parents=True, exist_ok=True)

    saved_any = False
    if PLANK_LAUNCHERS_DIR.is_dir():
        shutil.copytree(PLANK_LAUNCHERS_DIR, bak_dir / "launchers", dirs_exist_ok=True)
        saved_any = True
    if shutil.which("dconf") and os.environ.get("DISPLAY"):
        try:
            out = subprocess.run(
                ["dconf", "dump", PLANK_DCONF_PATH],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=3.0,
                check=False,
            )
            if out.returncode == 0 and out.stdout.strip():
                (bak_dir / "dconf_dock1.ini").write_text(out.stdout, encoding="utf-8")
                saved_any = True
        except (OSError, subprocess.SubprocessError):
            pass
    if not saved_any:
        shutil.rmtree(bak_dir, ignore_errors=True)
        return None
    return bak_dir


def install_plank_theme() -> Path:
    src = PROJECT_ROOT / "dock" / "theme" / "KaliOS-Sonoma"
    dest = PLANK_THEMES_DIR / "KaliOS-Sonoma"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "dock.theme", dest / "dock.theme")
    return dest


def generate_dockitems() -> List[Path]:
    PLANK_LAUNCHERS_DIR.mkdir(parents=True, exist_ok=True)
    app_dir = Path("/usr/share/applications")
    created: List[Path] = []
    seen_labels = set()

    for desktop_name, label in DEFAULT_APP_CANDIDATES:
        if label in seen_labels:
            continue
        desktop_file = app_dir / desktop_name
        if not desktop_file.is_file():
            continue
        seen_labels.add(label)
        item_path = PLANK_LAUNCHERS_DIR / desktop_name.replace(".desktop", ".dockitem")
        content = f"[PlankDockItemPreferences]\nLauncher=file://{desktop_file}\n"
        item_path.write_text(content, encoding="utf-8")
        created.append(item_path)

    # Also add KaliOS Settings launcher desktop entry & dockitem.
    user_apps = Path.home() / ".local" / "share" / "applications"
    user_apps.mkdir(parents=True, exist_ok=True)
    settings_desktop = user_apps / "kalios-settings.desktop"
    settings_desktop.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=KaliOS Settings\n"
        "Comment=Configure KaliOS Sonoma Edition\n"
        f"Exec=python3 -m settings_app.main\n"
        f"Path={PROJECT_ROOT}\n"
        "Icon=preferences-system\n"
        "Terminal=false\n"
        "Categories=Settings;DesktopSettings;\n",
        encoding="utf-8",
    )
    settings_item = PLANK_LAUNCHERS_DIR / "kalios-settings.dockitem"
    settings_item.write_text(
        f"[PlankDockItemPreferences]\nLauncher=file://{settings_desktop}\n",
        encoding="utf-8",
    )
    created.append(settings_item)
    return created


def apply_plank_settings(config: Dict[str, object]) -> Tuple[bool, str]:
    dock = config.get("dock", {}) if isinstance(config.get("dock"), dict) else {}
    install_plank_theme()
    items = generate_dockitems()

    if not shutil.which("dconf"):
        return False, f"Installed theme & {len(items)} dockitems; dconf missing so skipped live dock settings."
    if not os.environ.get("DISPLAY"):
        return False, f"Installed theme & {len(items)} dockitems; no DISPLAY for dconf apply."

    item_names = [p.name for p in items]
    settings_map = {
        "position": f"'{dock.get('position', 'bottom')}'",
        "alignment": f"'{dock.get('alignment', 'center')}'",
        "icon-size": str(int(dock.get("icon_size", 48))),
        "zoom-enabled": "true" if dock.get("zoom_enabled", True) else "false",
        "zoom-percent": str(int(dock.get("zoom_percent", 145))),
        "hide-mode": f"'{dock.get('hide_mode', 'intelligent')}'",
        "theme": f"'{dock.get('theme', 'KaliOS-Sonoma')}'",
        "pinned-only": "true" if dock.get("show_pinned_only", False) else "false",
        "dock-items": repr(item_names),
    }
    ok = 0
    for key, val in settings_map.items():
        try:
            res = subprocess.run(
                ["dconf", "write", f"{PLANK_DCONF_PATH}{key}", val],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2.0,
                check=False,
            )
            if res.returncode == 0:
                ok += 1
        except (OSError, subprocess.SubprocessError):
            pass
    return ok > 0, f"Applied {ok}/{len(settings_map)} Plank dock settings ({len(items)} items)"


def restore_plank_config(backup_dir: Path) -> Tuple[bool, str]:
    if not backup_dir.is_dir():
        return False, f"Backup dir not found: {backup_dir}"
    launchers_bak = backup_dir / "launchers"
    if launchers_bak.is_dir():
        if PLANK_LAUNCHERS_DIR.exists():
            shutil.rmtree(PLANK_LAUNCHERS_DIR, ignore_errors=True)
        shutil.copytree(launchers_bak, PLANK_LAUNCHERS_DIR, dirs_exist_ok=True)
    dconf_bak = backup_dir / "dconf_dock1.ini"
    if dconf_bak.is_file() and shutil.which("dconf") and os.environ.get("DISPLAY"):
        with open(dconf_bak, "r", encoding="utf-8") as fh:
            subprocess.run(
                ["dconf", "load", PLANK_DCONF_PATH],
                stdin=fh,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3.0,
                check=False,
            )
    return True, f"Restored Plank config from {backup_dir.name}"
