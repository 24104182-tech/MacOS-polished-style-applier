"""Automatic wallpaper color extraction and live panel theme synchronizer."""

from __future__ import annotations

import colorsys
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image

from core.config_manager import ConfigManager
from core.panel_sync import DOCK_IPC_SOCKET_PATH, TOP_BAR_IPC_SOCKET_PATH, send_socket_cmd
from core.process_manager import send_ipc

logger = logging.getLogger("kalios.wallpaper_palette")


@dataclass
class AdaptivePalette:
    wallpaper_path: str
    glass_tint: str
    accent_color: str
    rim_color: str
    dominant_rgb: Tuple[int, int, int]

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def _hsv_to_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return _rgb_to_hex(int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


_CACHED_PRIMARY_MON: Optional[str] = None


def _detect_primary_monitor_name() -> Optional[str]:
    global _CACHED_PRIMARY_MON
    if _CACHED_PRIMARY_MON is not None:
        return _CACHED_PRIMARY_MON
    if not os.environ.get("DISPLAY") or not shutil.which("xrandr"):
        return None
    try:
        out = subprocess.run(
            ["xrandr", "--query"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
            check=False,
        ).stdout
        first = None
        for line in out.splitlines():
            m = re.match(r"^(\S+)\s+connected\s+(primary\s+)?", line.strip())
            if m:
                if m.group(2):
                    _CACHED_PRIMARY_MON = m.group(1)
                    return _CACHED_PRIMARY_MON
                if first is None:
                    first = m.group(1)
        _CACHED_PRIMARY_MON = first
        return first
    except (OSError, subprocess.SubprocessError):
        return None


def detect_current_wallpaper(fallback: str = "") -> Optional[Path]:
    """Detect the currently active XFCE desktop wallpaper (prioritizing active monitor/workspace)."""
    if os.environ.get("DISPLAY") and shutil.which("xfconf-query"):
        try:
            res = subprocess.run(
                ["xfconf-query", "-c", "xfce4-desktop", "-lv"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2.5,
                check=False,
            )
            if res.returncode == 0:
                mon = _detect_primary_monitor_name()
                entries: List[Tuple[int, str]] = []
                for line in res.stdout.splitlines():
                    parts = line.split(None, 1)
                    if len(parts) != 2:
                        continue
                    prop, val = parts[0].strip(), parts[1].strip()
                    if not prop.endswith("/last-image") or not val or not Path(val).is_file():
                        continue
                    if mon and f"monitor{mon}/workspace0/" in prop:
                        rank = 0
                    elif mon and f"monitor{mon}/" in prop:
                        rank = 1
                    elif "workspace0/" in prop:
                        rank = 2
                    else:
                        rank = 3
                    entries.append((rank, val))
                if entries:
                    entries.sort(key=lambda item: item[0])
                    return Path(entries[0][1])
        except (OSError, subprocess.SubprocessError):
            pass

    if fallback and Path(fallback).is_file():
        return Path(fallback)
    return None


def extract_palette(image_path: Path) -> AdaptivePalette:
    """Extract a harmonious Liquid Glass tint, accent, and specular rim from any wallpaper."""
    with Image.open(image_path) as img:
        small = img.convert("RGB")
        small.thumbnail((160, 90), Image.Resampling.BILINEAR)
        # Quantize down to 12 rich clusters.
        pal_img = small.quantize(colors=12, method=Image.Quantize.MEDIANCUT)
        palette = pal_img.getpalette() or []
        counts = sorted(pal_img.getcolors(maxcolors=256) or [], reverse=True)

    candidates: List[Tuple[float, int, int, int, float, float, float]] = []
    for count, idx in counts:
        base = idx * 3
        if base + 2 >= len(palette):
            continue
        r, g, b = palette[base], palette[base + 1], palette[base + 2]
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        # Filter near-pure black and clipped white so crimson/cobalt/emerald hues win cleanly!
        if v < 0.14 or (s < 0.08 and v > 0.88):
            continue
        # Score strongly favors vibrant hues while still weighing visual area.
        score = (count ** 0.45) * (0.25 + s * 1.95) * (0.45 + min(v, 0.90) * 0.65)
        candidates.append((score, r, g, b, h, s, v))

    if not candidates:
        # Neutral monochrome wallpaper fallback (sleek dark slate & silver-blue rim).
        return AdaptivePalette(
            wallpaper_path=str(image_path),
            glass_tint="#1A1F2E",
            accent_color="#94A3B8",
            rim_color="#DCE6FF",
            dominant_rgb=(26, 31, 46),
        )

    candidates.sort(key=lambda c: c[0], reverse=True)
    _, r, g, b, h, s, v = candidates[0]

    # Harmonized glass surface: deep, richly tinted shade so white text stays razor-crisp.
    tint_s = min(0.72, max(0.28, s * 0.85))
    tint_v = 0.24 if s > 0.25 else 0.18
    glass_tint = _hsv_to_hex(h, tint_s, tint_v)

    # Vibrant luminous accent for gauges, progress bars, active dots, and selected tabs.
    acc_s = min(0.86, max(0.45, s * 1.05))
    acc_v = min(0.98, max(0.78, v * 1.12))
    accent_color = _hsv_to_hex(h, acc_s, acc_v)

    # Soft ice-tinted specular rim highlight harmonizing with the wallpaper hue.
    rim_s = min(0.28, max(0.10, s * 0.32))
    rim_color = _hsv_to_hex(h, rim_s, 0.96)

    return AdaptivePalette(
        wallpaper_path=str(image_path),
        glass_tint=glass_tint,
        accent_color=accent_color,
        rim_color=rim_color,
        dominant_rgb=(r, g, b),
    )


def apply_palette(palette: AdaptivePalette, config_mgr: Optional[ConfigManager] = None) -> bool:
    """Persist extracted palette to settings.json and hot-reload all running KaliOS panels."""
    cfg = config_mgr or ConfigManager()
    cfg.set("dynamic_island", "glass_tint", palette.glass_tint, autosave=False)
    cfg.set("appearance", "accent_color", palette.accent_color, autosave=False)
    cfg.set("appearance", "rim_color", palette.rim_color, autosave=False)
    cfg.set("appearance", "wallpaper_path", palette.wallpaper_path, autosave=False)
    ok = cfg.save()
    if ok:
        send_ipc({"action": "reload"})
        send_socket_cmd(DOCK_IPC_SOCKET_PATH, {"action": "reload"})
        send_socket_cmd(TOP_BAR_IPC_SOCKET_PATH, {"action": "reload"})
    return ok


def sync_from_current_wallpaper(config_mgr: Optional[ConfigManager] = None) -> Optional[AdaptivePalette]:
    """Detect current wallpaper, extract harmonious colors, apply & broadcast."""
    cfg = config_mgr or ConfigManager()
    wp = detect_current_wallpaper(str(cfg.get("appearance", "wallpaper_path", "")))
    if wp is None or not wp.is_file():
        return None
    pal = extract_palette(wp)
    apply_palette(pal, cfg)
    return pal


class WallpaperThemeWatcher:
    """Lightweight daemon thread that watches for wallpaper changes and re-themes panels automatically."""

    def __init__(self, config_mgr: ConfigManager, interval_s: float = 12.0) -> None:
        self.cfg = config_mgr
        self.interval_s = max(4.0, interval_s)
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_sig: Optional[Tuple[str, float]] = None

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    def _loop(self) -> None:
        while self._running:
            try:
                if bool(self.cfg.get("appearance", "auto_wallpaper_theme", True)):
                    wp = detect_current_wallpaper(str(self.cfg.get("appearance", "wallpaper_path", "")))
                    if wp is not None and wp.is_file():
                        sig = (str(wp), wp.stat().st_mtime)
                        if sig != self._last_sig:
                            self._last_sig = sig
                            pal = extract_palette(wp)
                            logger.info(
                                "Auto wallpaper palette (%s): tint=%s accent=%s rim=%s",
                                wp.name,
                                pal.glass_tint,
                                pal.accent_color,
                                pal.rim_color,
                            )
                            apply_palette(pal, self.cfg)
            except Exception as exc:
                logger.debug("Wallpaper theme watcher error: %s", exc)
            time.sleep(self.interval_s)


if __name__ == "__main__":
    import json
    import sys

    cfg = ConfigManager()
    wp = detect_current_wallpaper(str(cfg.get("appearance", "wallpaper_path", "")))
    if not wp:
        print("No active wallpaper detected.")
        raise SystemExit(1)
    pal = extract_palette(wp)
    if "--apply" in sys.argv:
        apply_palette(pal, cfg)
    print(json.dumps(pal.to_dict(), indent=2))
