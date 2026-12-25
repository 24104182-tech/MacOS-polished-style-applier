"""Cached, low-overhead window preview capture with safe fallback."""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

from core import RUNTIME_DIR

CACHE_DIR = RUNTIME_DIR / "task_view_previews"


class PreviewCache:
    """Captures and caches lightweight PNG thumbnails for open X11 windows."""

    def __init__(self, ttl_s: float = 4.0) -> None:
        self.ttl_s = max(1.0, ttl_s)
        self._cache: Dict[int, Tuple[float, Path]] = {}
        self._has_import = shutil.which("import") is not None
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def get_cached(self, xid: int) -> Optional[Path]:
        """Instant non-blocking lookup of an existing cached thumbnail."""
        cached = self._cache.get(xid)
        if cached is not None and cached[1].is_file():
            return cached[1]
        return None

    def is_stale(self, xid: int, minimized: bool = False) -> bool:
        """Return True when a fresh capture should be requested off the GTK thread."""
        if minimized or not self._has_import:
            return False
        cached = self._cache.get(xid)
        if cached is None or not cached[1].is_file():
            return True
        return (time.monotonic() - cached[0]) >= self.ttl_s

    def get_preview(
        self, xid: int, max_w: int = 320, max_h: int = 190, minimized: bool = False
    ) -> Optional[Path]:
        now = time.monotonic()
        cached = self._cache.get(xid)
        if cached is not None:
            ts, path = cached
            if path.is_file() and (minimized or (now - ts) < self.ttl_s):
                return path
        if minimized or not self._has_import:
            return None

        out_path = CACHE_DIR / f"win_{xid}.png"
        try:
            res = subprocess.run(
                [
                    "import",
                    "-window",
                    hex(xid),
                    "-resize",
                    f"{max_w}x{max_h}",
                    "-quality",
                    "75",
                    str(out_path),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.1,
                check=False,
            )
            if res.returncode == 0 and out_path.is_file():
                self._cache[xid] = (now, out_path)
                return out_path
        except (OSError, subprocess.SubprocessError):
            pass
        return cached[1] if (cached and cached[1].is_file()) else None

    def cleanup_stale(self, active_xids: set[int]) -> None:
        for xid in list(self._cache.keys()):
            if xid not in active_xids:
                _, path = self._cache.pop(xid)
                try:
                    if path.exists():
                        path.unlink()
                except OSError:
                    pass
