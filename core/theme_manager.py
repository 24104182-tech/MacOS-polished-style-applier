"""Safe theme, icon, font, XFCE window manager, and wallpaper manager."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core import BACKUP_DIR, DATA_DIR, PROJECT_ROOT

logger = logging.getLogger(__name__)


def _xfconf_get(channel: str, prop: str) -> Optional[str]:
    if not os.environ.get("DISPLAY") or not shutil.which("xfconf-query"):
        return None
    try:
        res = subprocess.run(
            ["xfconf-query", "-c", channel, "-p", prop],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.5,
            check=False,
        )
        return res.stdout.strip() if res.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _xfconf_set(channel: str, prop: str, value: str, vtype: str = "string") -> bool:
    if not os.environ.get("DISPLAY") or not shutil.which("xfconf-query"):
        return False
    try:
        res = subprocess.run(
            ["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", vtype, "-s", value],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=2.5,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def find_theme_dirs() -> List[Path]:
    return [
        Path.home() / ".local" / "share" / "themes",
        Path.home() / ".themes",
        Path("/usr/share/themes"),
    ]


def find_icon_dirs() -> List[Path]:
    return [
        Path.home() / ".local" / "share" / "icons",
        Path.home() / ".icons",
        Path("/usr/share/icons"),
    ]


def theme_exists(name: str, search_dirs: Optional[List[Path]] = None) -> bool:
    if not name:
        return False
    for base in search_dirs or find_theme_dirs():
        if (base / name).is_dir():
            return True
    return False


def resolve_gtk_theme(config: Dict[str, object]) -> str:
    app = config.get("appearance", {}) if isinstance(config.get("appearance"), dict) else {}
    mode = app.get("mode", "dark")
    if mode == "light":
        preferred = str(app.get("gtk_theme_light", "WhiteSur-Light"))
        fallback = str(app.get("fallback_gtk_theme_light", "Kali-Light"))
    else:
        preferred = str(app.get("gtk_theme_dark", "WhiteSur-Dark"))
        fallback = str(app.get("fallback_gtk_theme_dark", "Kali-Dark"))
    for cand in (preferred, fallback, "Adwaita-dark" if mode == "dark" else "Adwaita"):
        if theme_exists(cand, find_theme_dirs()):
            return cand
    return fallback


def resolve_icon_theme(config: Dict[str, object]) -> str:
    app = config.get("appearance", {}) if isinstance(config.get("appearance"), dict) else {}
    mode = app.get("mode", "dark")
    preferred = str(app.get("icon_theme_light" if mode == "light" else "icon_theme_dark", "WhiteSur-dark"))
    fallback = str(app.get("fallback_icon_theme", "Flat-Remix-Blue-Dark"))
    for cand in (preferred, fallback, "Adwaita"):
        if theme_exists(cand, find_icon_dirs()):
            return cand
    return fallback


def list_installed_gtk_themes() -> List[str]:
    found = set()
    for base in find_theme_dirs():
        if base.is_dir():
            for child in base.iterdir():
                if child.is_dir() and ((child / "gtk-3.0").is_dir() or (child / "xfwm4").is_dir()):
                    found.add(child.name)
    return sorted(found)


def list_installed_icon_themes() -> List[str]:
    found = set()
    for base in find_icon_dirs():
        if base.is_dir():
            for child in base.iterdir():
                if child.is_dir() and (child / "index.theme").is_file():
                    found.add(child.name)
    return sorted(found)


def backup_xfce_appearance(tag: str = "appearance") -> Optional[Path]:
    """Snapshot current XFCE theme, icon, font, xfwm4, and backdrop settings."""
    if not os.environ.get("DISPLAY"):
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = BACKUP_DIR / f"{tag}_{ts}.json"
    keys = [
        ("xsettings", "/Net/ThemeName"),
        ("xsettings", "/Net/IconThemeName"),
        ("xsettings", "/Gtk/FontName"),
        ("xfwm4", "/general/theme"),
        ("xfwm4", "/general/button_layout"),
        ("xfwm4", "/general/title_font"),
        ("xfwm4", "/general/use_compositing"),
    ]
    snapshot: Dict[str, Optional[str]] = {}
    for ch, prop in keys:
        snapshot[f"{ch}:{prop}"] = _xfconf_get(ch, prop)

    # Also capture backdrop image properties.
    if shutil.which("xfconf-query"):
        try:
            res = subprocess.run(
                ["xfconf-query", "-c", "xfce4-desktop", "-lv"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=3.0,
                check=False,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    parts = line.split(None, 1)
                    if len(parts) == 2 and parts[0].endswith("/last-image"):
                        snapshot[f"xfce4-desktop:{parts[0]}"] = parts[1]
        except (OSError, subprocess.SubprocessError):
            pass

    out_file.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    # Rotate repeated pre_apply snapshots while always preserving the earliest baseline.
    try:
        snaps = sorted(BACKUP_DIR.glob(f"{prefix}_*.json"))
        if len(snaps) > 9:
            for old in snaps[1:-8]:
                old.unlink(missing_ok=True)
    except OSError:
        pass
    return out_file


def restore_xfce_appearance(backup_file: Path) -> Tuple[bool, str]:
    if not backup_file.is_file():
        return False, f"Backup not found: {backup_file}"
    if not os.environ.get("DISPLAY"):
        return False, "No active X11 DISPLAY; cannot run xfconf-query"
    try:
        snapshot = json.loads(backup_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"Invalid backup file: {exc}"

    restored = 0
    for key, val in snapshot.items():
        if val is None or ":" not in key:
            continue
        channel, prop = key.split(":", 1)
        vtype = "bool" if val.lower() in ("true", "false") and prop == "/general/use_compositing" else "string"
        if _xfconf_set(channel, prop, val, vtype):
            restored += 1
    return True, f"Restored {restored} XFCE settings from {backup_file.name}"


def sync_gtk_settings_ini(
    gtk_theme: str,
    icon_theme: str,
    font_family: str = "Inter",
    font_size: int = 10,
    cursor_theme: str = "WhiteSur-cursors",
    decoration_layout: str = "icon,menu:minimize,maximize,close",
) -> None:
    """Keep GTK 3.0 and GTK 4.0 settings.ini aligned with xsettings / gsettings."""
    import configparser
    updates = {
        "gtk-icon-theme-name": icon_theme,
        "gtk-font-name": f"{font_family} {font_size}",
        "gtk-cursor-theme-name": cursor_theme,
        "gtk-decoration-layout": decoration_layout,
        "gtk-application-prefer-dark-theme": "true" if "dark" in gtk_theme.lower() else "false",
    }
    for ver in ("gtk-3.0", "gtk-4.0"):
        ini_path = Path.home() / ".config" / ver / "settings.ini"
        if not ini_path.parent.is_dir():
            continue
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str  # preserve case
        if ini_path.is_file():
            cp.read(ini_path, encoding="utf-8")
        if "Settings" not in cp:
            cp.add_section("Settings")
        if ver == "gtk-3.0":
            cp.set("Settings", "gtk-theme-name", gtk_theme)
        for k, v in updates.items():
            cp.set("Settings", k, v)
        try:
            with open(ini_path, "w", encoding="utf-8") as fh:
                cp.write(fh, space_around_delimiters=False)
        except OSError as exc:
            logger.warning("Failed syncing %s: %s", ini_path, exc)


def apply_appearance(config: Dict[str, object], create_backup: bool = True) -> Dict[str, object]:
    """Apply resolved GTK theme, icons, font, xfwm4 layout, and optional wallpaper."""
    result: Dict[str, object] = {
        "applied": False,
        "gtk_theme": resolve_gtk_theme(config),
        "icon_theme": resolve_icon_theme(config),
        "backup": None,
        "messages": [],
    }
    if not os.environ.get("DISPLAY") or not shutil.which("xfconf-query"):
        result["messages"].append("No active XFCE display; theme saved to config for next login.")
        return result

    if create_backup:
        bak = backup_xfce_appearance("pre_apply")
        result["backup"] = str(bak) if bak else None

    app = config.get("appearance", {}) if isinstance(config.get("appearance"), dict) else {}
    gtk_theme = str(result["gtk_theme"])
    icon_theme = str(result["icon_theme"])
    font_family = str(app.get("font_family", "Inter"))
    font_size = int(app.get("font_size", 10))
    wallpaper = str(app.get("wallpaper_path", "") or "")

    ok_count = 0
    if _xfconf_set("xsettings", "/Net/ThemeName", gtk_theme):
        ok_count += 1
    if _xfconf_set("xsettings", "/Net/IconThemeName", icon_theme):
        ok_count += 1
    if _xfconf_set("xsettings", "/Gtk/FontName", f"{font_family} {font_size}"):
        ok_count += 1
    if theme_exists(gtk_theme, find_theme_dirs()):
        if (Path("/usr/share/themes") / gtk_theme / "xfwm4").is_dir() or (
            Path.home() / ".local" / "share" / "themes" / gtk_theme / "xfwm4"
        ).is_dir() or (Path.home() / ".themes" / gtk_theme / "xfwm4").is_dir():
            _xfconf_set("xfwm4", "/general/theme", gtk_theme)
    # Windows-style 3 window controls on the right: Menu | Minimize, Maximize, Close
    _xfconf_set("xfwm4", "/general/button_layout", "O|HMC")
    _xfconf_set("xsettings", "/Gtk/DecorationLayout", "icon,menu:minimize,maximize,close")
    _xfconf_set("xfwm4", "/general/title_font", f"{font_family} Medium {font_size}")
    sync_gtk_settings_ini(gtk_theme=gtk_theme, icon_theme=icon_theme, font_family=font_family, font_size=font_size)

    if wallpaper and Path(wallpaper).is_file():
        apply_wallpaper(Path(wallpaper))
        result["messages"].append(f"Applied wallpaper: {wallpaper}")

    result["applied"] = ok_count > 0
    result["messages"].append(f"Applied GTK={gtk_theme}, Icons={icon_theme}, Font={font_family} {font_size}")
    return result


def ensure_default_wallpaper() -> Optional[Path]:
    """Generate the offline Sonoma-inspired dark aurora wallpaper if absent."""
    target = DATA_DIR / "wallpapers" / "kalios-sonoma-dark.png"
    if target.is_file():
        return target
    gen_script = PROJECT_ROOT / "themes" / "wallpapers" / "generate_wallpaper.py"
    if not gen_script.is_file():
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["python3", str(gen_script), str(target)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return target if target.is_file() else None


def apply_wallpaper(image_path: Path) -> bool:
    if not image_path.is_file() or not os.environ.get("DISPLAY") or not shutil.which("xfconf-query"):
        return False
    try:
        res = subprocess.run(
            ["xfconf-query", "-c", "xfce4-desktop", "-lv"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3.0,
            check=False,
        )
        if res.returncode != 0:
            return False
        props = [
            line.split()[0]
            for line in res.stdout.splitlines()
            if line.strip() and line.split()[0].endswith("/last-image")
        ]
        if not props:
            return False
        ok = False
        for prop in props:
            if _xfconf_set("xfce4-desktop", prop, str(image_path)):
                ok = True
        return ok
    except (OSError, subprocess.SubprocessError):
        return False
