"""Validated JSON configuration manager with atomic writes and safe defaults."""

from __future__ import annotations

import copy
import json
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from core import DEFAULT_CONFIG_PATH, PROJECT_SETTINGS_PATH, USER_SETTINGS_PATH

logger = logging.getLogger(__name__)

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

# (section, key): (validator_type, bounds_or_choices)
CONSTRAINTS: Dict[Tuple[str, str], Tuple[str, Any]] = {
    ("appearance", "mode"): ("enum", ("dark", "light")),
    ("appearance", "accent_color"): ("hex", None),
    ("appearance", "rim_color"): ("hex", None),
    ("appearance", "auto_wallpaper_theme"): ("bool", None),
    ("appearance", "font_size"): ("int", (7, 18)),
    ("dynamic_island", "enabled"): ("bool", None),
    ("dynamic_island", "width"): ("int", (220, 900)),
    ("dynamic_island", "height"): ("int", (30, 96)),
    ("dynamic_island", "expanded_width"): ("int", (380, 1100)),
    ("dynamic_island", "expanded_height"): ("int", (200, 720)),
    ("dynamic_island", "corner_radius"): ("int", (0, 48)),
    ("dynamic_island", "expanded_corner_radius"): ("int", (0, 48)),
    ("dynamic_island", "top_margin"): ("int", (0, 120)),
    ("dynamic_island", "pos_x"): ("int", (-1, 10000)),
    ("dynamic_island", "pos_y"): ("int", (-1, 10000)),
    ("dynamic_island", "locked"): ("bool", None),
    ("dynamic_island", "reserve_strut"): ("bool", None),
    ("dynamic_island", "intellihide"): ("bool", None),
    ("dynamic_island", "monitor_index"): ("int", (-1, 15)),
    ("dynamic_island", "opacity"): ("float", (0.25, 1.0)),
    ("dynamic_island", "glass_tint"): ("hex", None),
    ("dynamic_island", "border_opacity"): ("float", (0.0, 1.0)),
    ("dynamic_island", "animation_speed"): ("float", (0.25, 3.0)),
    ("dynamic_island", "auto_collapse_seconds"): ("int", (0, 300)),
    ("dynamic_island", "poll_interval_ms"): ("int", (500, 30000)),
    ("dynamic_island", "notification_duration_ms"): ("int", (1000, 15000)),
    ("dynamic_island", "notification_low_battery_threshold"): ("int", (5, 50)),
    ("dynamic_island", "default_tab"): ("enum", ("overview", "system", "network", "media", "audio")),
    ("top_bar", "height"): ("int", (22, 48)),
    ("top_bar", "top_margin"): ("int", (0, 40)),
    ("top_bar", "side_margin"): ("int", (0, 120)),
    ("top_bar", "corner_radius"): ("int", (0, 24)),
    ("top_bar", "opacity"): ("float", (0.2, 1.0)),
    ("effects", "profile"): ("enum", ("performance", "balanced", "premium")),
    ("effects", "compositor"): ("enum", ("picom", "xfwm4", "none")),
    ("effects", "backend"): ("enum", ("auto", "glx", "xrender", "egl")),
    ("effects", "blur_method"): ("enum", ("dual_kawase", "kernel", "gaussian", "none")),
    ("effects", "blur_strength"): ("int", (0, 20)),
    ("effects", "corner_radius"): ("int", (0, 32)),
    ("dock", "position"): ("enum", ("bottom", "top", "left", "right")),
    ("dock", "alignment"): ("enum", ("center", "start", "end", "fill")),
    ("dock", "icon_size"): ("int", (24, 128)),
    ("dock", "zoom_percent"): ("int", (100, 250)),
    ("dock", "hide_mode"): ("enum", ("none", "intelligent", "autohide", "window-dodge")),
    ("dock", "use_liquid_dock"): ("bool", None),
    ("cursor", "dynamic_scale_enabled"): ("bool", None),
    ("cursor", "motion_threshold_px"): ("int", (80, 1200)),
    ("cursor", "max_scale"): ("float", (1.4, 4.5)),
    ("gestures", "enabled"): ("bool", None),
    ("gestures", "backend"): ("enum", ("auto", "touchegg", "libinput-gestures", "evdev", "shortcuts")),
    ("gestures", "sensitivity"): ("float", (0.4, 2.5)),
    ("gestures", "threshold_px"): ("int", (40, 400)),
    ("gestures", "debounce_ms"): ("int", (150, 1500)),
    ("task_view", "enabled"): ("bool", None),
    ("task_view", "card_width"): ("int", (180, 420)),
    ("task_view", "grid_spacing"): ("int", (8, 40)),
    ("task_view", "preview_refresh_s"): ("float", (1.0, 30.0)),
    ("task_view", "animation_speed"): ("float", (0.25, 3.0)),
    ("control_center", "enabled"): ("bool", None),
    ("control_center", "position"): ("enum", ("top-right", "bottom-right")),
    ("control_center", "accent_mode"): ("enum", ("amber", "wallpaper")),
    ("control_center", "show_status_pill"): ("bool", None),
    ("control_center", "pill_intellihide"): ("bool", None),
    ("control_center", "pill_top_margin"): ("int", (0, 60)),
    ("control_center", "top_margin"): ("int", (0, 120)),
    ("control_center", "width"): ("int", (280, 760)),
    ("control_center", "bottom_margin"): ("int", (0, 200)),
    ("control_center", "right_margin"): ("int", (0, 200)),
    ("control_center", "opacity"): ("float", (0.35, 1.0)),
    ("control_center", "blur_intensity"): ("int", (0, 20)),
    ("system", "overlay_idle_exit_s"): ("int", (0, 3600)),
    ("system", "log_level"): ("enum", ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")),
}


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = deep_merge(merged[k], v)
        else:
            merged[k] = copy.deepcopy(v)
    return merged


def _coerce_and_validate(
    section: str, key: str, value: Any, default_val: Any
) -> Tuple[Any, Optional[str]]:
    rule = CONSTRAINTS.get((section, key))
    if not rule:
        if isinstance(default_val, bool):
            return (value if isinstance(value, bool) else default_val), None
        if isinstance(default_val, int) and not isinstance(default_val, bool):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return int(value), None
            return default_val, f"{section}.{key}: expected int, reset to default"
        if isinstance(default_val, float):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return float(value), None
            return default_val, f"{section}.{key}: expected float, reset to default"
        if isinstance(default_val, str):
            return (value if isinstance(value, str) else default_val), None
        return value, None

    kind, extra = rule
    if kind == "bool":
        if isinstance(value, bool):
            return value, None
        return default_val, f"{section}.{key}: expected boolean"
    if kind == "int":
        lo, hi = extra
        try:
            if isinstance(value, bool):
                raise ValueError("bool is not int")
            num = int(round(float(value)))
        except (TypeError, ValueError):
            return default_val, f"{section}.{key}: invalid integer {value!r}"
        clamped = max(lo, min(hi, num))
        if clamped != num:
            return clamped, f"{section}.{key}: clamped {num} -> {clamped}"
        return clamped, None
    if kind == "float":
        lo, hi = extra
        try:
            if isinstance(value, bool):
                raise ValueError("bool is not float")
            num = float(value)
        except (TypeError, ValueError):
            return default_val, f"{section}.{key}: invalid float {value!r}"
        clamped = max(lo, min(hi, num))
        if clamped != num:
            return clamped, f"{section}.{key}: clamped {num} -> {clamped}"
        return clamped, None
    if kind == "enum":
        if isinstance(value, str) and value in extra:
            return value, None
        return default_val, f"{section}.{key}: invalid value {value!r} (allowed: {extra})"
    if kind == "hex":
        if isinstance(value, str) and HEX_COLOR_RE.match(value.strip()):
            return value.strip().upper(), None
        return default_val, f"{section}.{key}: invalid hex color {value!r}"
    return value, None


def validate_config(
    data: Dict[str, Any], defaults: Dict[str, Any]
) -> Tuple[Dict[str, Any], List[str]]:
    """Merge user config over defaults and clamp/repair invalid entries."""
    warnings: List[str] = []
    merged = deep_merge(defaults, data if isinstance(data, dict) else {})
    for section, default_sec in defaults.items():
        if not isinstance(default_sec, dict):
            continue
        sec_val = merged.get(section)
        if not isinstance(sec_val, dict):
            warnings.append(f"{section}: invalid section, restored defaults")
            merged[section] = copy.deepcopy(default_sec)
            continue
        for key, def_val in default_sec.items():
            if key in sec_val:
                fixed, warn = _coerce_and_validate(section, key, sec_val[key], def_val)
                sec_val[key] = fixed
                if warn:
                    warnings.append(warn)
    return merged, warnings


class ConfigManager:
    """Loads, validates, persists, and watches KaliOS Sonoma configuration."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.default_path = DEFAULT_CONFIG_PATH
        self.path = Path(path) if path else self._resolve_active_path()
        self.defaults = self._read_json_safe(self.default_path) or {}
        self.data: Dict[str, Any] = copy.deepcopy(self.defaults)
        self.warnings: List[str] = []
        self._listeners: List[Callable[[Dict[str, Any]], None]] = []
        self.load()

    def _resolve_active_path(self) -> Path:
        if USER_SETTINGS_PATH.is_file():
            return USER_SETTINGS_PATH
        if PROJECT_SETTINGS_PATH.is_file():
            return USER_SETTINGS_PATH if not os.access(PROJECT_SETTINGS_PATH, os.W_OK) else USER_SETTINGS_PATH
        return USER_SETTINGS_PATH

    @staticmethod
    def _read_json_safe(path: Path) -> Optional[Dict[str, Any]]:
        if not path.is_file():
            return None
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(content, dict):
                return content
            logger.warning("Config file %s does not contain a JSON object", path)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to parse config %s: %s", path, exc)
        return None

    def load(self) -> Dict[str, Any]:
        raw: Optional[Dict[str, Any]] = None
        if self.path.is_file():
            raw = self._read_json_safe(self.path)
            if raw is None:
                # Preserve corrupt file for user inspection instead of silently destroying it.
                corrupt_bak = self.path.with_suffix(".json.corrupt")
                try:
                    if not corrupt_bak.exists():
                        self.path.replace(corrupt_bak)
                except OSError:
                    pass
                self.warnings = [f"Malformed config at {self.path}; loaded defaults"]
        elif self.path == USER_SETTINGS_PATH and PROJECT_SETTINGS_PATH.is_file():
            raw = self._read_json_safe(PROJECT_SETTINGS_PATH)

        validated, warns = validate_config(raw or {}, self.defaults)
        self.data = validated
        self.warnings.extend(warns)
        for w in warns:
            logger.warning("Config validation: %s", w)
        return self.data

    def save(self, data: Optional[Dict[str, Any]] = None) -> bool:
        if data is not None:
            validated, warns = validate_config(data, self.defaults)
            self.data = validated
            self.warnings = warns
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.data, indent=2) + "\n"
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=".settings.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, str(self.path))
        except OSError as exc:
            logger.error("Failed to save config %s: %s", self.path, exc)
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            return False
        self._notify()
        return True

    def reset_to_defaults(self) -> Dict[str, Any]:
        self.data = copy.deepcopy(self.defaults)
        self.warnings = []
        self.save()
        return self.data

    def get(self, section: str, key: str, fallback: Any = None) -> Any:
        return self.data.get(section, {}).get(
            key, self.defaults.get(section, {}).get(key, fallback)
        )

    def set(self, section: str, key: str, value: Any, autosave: bool = False) -> Any:
        default_val = self.defaults.get(section, {}).get(key)
        fixed, warn = _coerce_and_validate(section, key, value, default_val)
        if warn:
            logger.warning("Config validation: %s", warn)
        self.data.setdefault(section, {})[key] = fixed
        if autosave:
            self.save()
        return fixed

    def add_listener(self, cb: Callable[[Dict[str, Any]], None]) -> None:
        self._listeners.append(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            try:
                cb(self.data)
            except Exception as exc:
                logger.exception("Config listener failed: %s", exc)
