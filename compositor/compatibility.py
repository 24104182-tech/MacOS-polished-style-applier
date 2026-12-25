"""Picom version detection, config generation, validation, and safe XFCE switchover."""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core import BACKUP_DIR, CONFIG_DIR, PROJECT_ROOT

logger = logging.getLogger(__name__)

USER_PICOM_CONF = Path.home() / ".config" / "picom" / "picom.conf"
GENERATED_PICOM_CONF = CONFIG_DIR / "picom.conf"


@dataclass
class PicomCapabilities:
    installed: bool = False
    version: str = ""
    major: int = 0
    supports_rules: bool = False
    supports_dual_kawase: bool = False
    supports_corner_radius: bool = False
    supports_glx: bool = False
    supports_animations: bool = False
    recommended_backend: str = "xrender"


def detect_picom_capabilities(is_vm_or_sw: bool = False) -> PicomCapabilities:
    caps = PicomCapabilities()
    if not shutil.which("picom"):
        return caps
    caps.installed = True
    try:
        ver_out = subprocess.run(
            ["picom", "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.5,
            check=False,
        ).stdout.strip()
        caps.version = ver_out
        m = re.search(r"v?(\d+)", ver_out)
        caps.major = int(m.group(1)) if m else 0
    except (OSError, subprocess.SubprocessError):
        pass

    try:
        help_out = subprocess.run(
            ["picom", "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=2.5,
            check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        help_out = ""

    caps.supports_glx = "glx" in help_out.lower() or caps.major >= 8
    caps.supports_rules = caps.major >= 12
    caps.supports_corner_radius = caps.major >= 10
    caps.supports_dual_kawase = caps.major >= 9
    caps.supports_animations = caps.major >= 12
    caps.recommended_backend = "xrender" if is_vm_or_sw else ("glx" if caps.supports_glx else "xrender")
    return caps


PROFILES: Dict[str, Dict[str, object]] = {
    "performance": {
        "blur_enabled": False,
        "blur_method": "none",
        "blur_strength": 0,
        "shadows_enabled": False,
        "shadow_radius": 6,
        "corner_radius": 8,
        "fading": False,
        "fade_delta": 10,
        "animations": False,
    },
    "balanced": {
        "blur_enabled": True,
        "blur_method": "dual_kawase",
        "blur_strength": 4,
        "shadows_enabled": True,
        "shadow_radius": 12,
        "corner_radius": 12,
        "fading": True,
        "fade_delta": 8,
        "animations": True,
    },
    "premium": {
        "blur_enabled": True,
        "blur_method": "dual_kawase",
        "blur_strength": 7,
        "shadows_enabled": True,
        "shadow_radius": 18,
        "corner_radius": 14,
        "fading": True,
        "fade_delta": 6,
        "animations": True,
    },
}


def apply_profile_to_config(config: Dict[str, object], profile_name: str) -> Dict[str, object]:
    """Apply a performance profile preset across effects and Dynamic Island animation keys."""
    name = (profile_name or "balanced").strip().lower()
    if name not in PROFILES:
        name = "balanced"
    prof = PROFILES[name]
    eff = config.setdefault("effects", {})
    if isinstance(eff, dict):
        eff["profile"] = name
        eff["blur_enabled"] = bool(prof["blur_enabled"])
        eff["blur_method"] = str(prof["blur_method"])
        eff["blur_strength"] = int(prof["blur_strength"])
        eff["shadows_enabled"] = bool(prof["shadows_enabled"])
        eff["corner_radius"] = int(prof["corner_radius"])
        eff["fading"] = bool(prof["fading"])
        eff["animations"] = bool(prof["animations"])
    di = config.setdefault("dynamic_island", {})
    if isinstance(di, dict):
        di["animations_enabled"] = bool(prof["animations"])
    return config


def restart_picom(conf_path: Path, restore_xfwm_on_fail: bool = True) -> Tuple[bool, str]:
    """Gracefully stop any running Picom and relaunch with the given config."""
    if not os.environ.get("DISPLAY"):
        return False, "No active DISPLAY; cannot restart Picom"
    if not shutil.which("picom"):
        return False, "Picom not installed"
    if _picom_running():
        subprocess.run(["pkill", "-TERM", "-x", "picom"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline and _picom_running():
            time.sleep(0.1)
        if _picom_running():
            subprocess.run(["pkill", "-KILL", "-x", "picom"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            time.sleep(0.2)
    return safe_start_picom(conf_path, restore_xfwm_on_fail=restore_xfwm_on_fail)


def generate_picom_config(
    config: Dict[str, object],
    caps: Optional[PicomCapabilities] = None,
    output_path: Path = GENERATED_PICOM_CONF,
) -> Path:
    """Generate a version-safe, profile-tuned Picom config (blur scoped ONLY to KaliOS glass surfaces)."""
    caps = caps or detect_picom_capabilities()
    eff = config.get("effects", {}) if isinstance(config.get("effects"), dict) else {}
    profile_name = str(eff.get("profile", "balanced")).lower()
    prof = PROFILES.get(profile_name, PROFILES["balanced"])

    req_backend = str(eff.get("backend", "auto"))
    backend = caps.recommended_backend if req_backend == "auto" else req_backend
    if backend not in ("glx", "xrender", "egl"):
        backend = "xrender"

    vsync = bool(eff.get("vsync", True)) and backend != "xrender"
    shadows = bool(eff.get("shadows_enabled", prof["shadows_enabled"])) if profile_name != "performance" else False
    shadow_radius = int(prof["shadow_radius"])
    fading = bool(eff.get("fading", prof["fading"])) if profile_name != "performance" else False
    fade_delta = int(prof["fade_delta"])
    corner_radius = (
        int(prof["corner_radius"] if profile_name == "performance" else eff.get("corner_radius", prof["corner_radius"]))
        if caps.supports_corner_radius
        else 0
    )
    blur_req = bool(eff.get("blur_enabled", prof["blur_enabled"])) and bool(prof["blur_enabled"])
    blur_method = str(prof["blur_method"] if profile_name != "premium" else eff.get("blur_method", prof["blur_method"]))
    blur_strength = max(0, min(20, int(prof["blur_strength"])))

    use_blur = blur_req and backend in ("glx", "egl") and blur_method != "none" and blur_strength > 0
    if use_blur and blur_method == "dual_kawase" and not caps.supports_dual_kawase:
        blur_method = "kernel"
    if not use_blur:
        blur_method = "none"

    b = lambda v: "true" if v else "false"
    lines = [
        f"# Auto-generated by KaliOS Sonoma Edition (Picom {caps.version or 'unknown'}, profile={profile_name})",
        f'backend = "{backend}";',
        f"vsync = {b(vsync)};",
        "use-damage = true;",
        "unredir-if-possible = true;",
        "detect-rounded-corners = true;",
        "detect-client-opacity = true;",
        "detect-transient = true;",
        "",
        f"shadow = {b(shadows)};",
        f"shadow-radius = {shadow_radius};",
        "shadow-opacity = 0.36;",
        "shadow-offset-x = -10;",
        "shadow-offset-y = -8;",
        'shadow-color = "#000000";',
        "crop-shadow-to-monitor = true;",
        "",
        f"fading = {b(fading)};",
        "fade-in-step = 0.06;",
        "fade-out-step = 0.06;",
        f"fade-delta = {fade_delta};",
        "no-fading-destroyed-argb = true;",
        "",
        f"corner-radius = {corner_radius};",
        "",
        "# Global blur OFF for high performance; enabled per-window for KaliOS glass surfaces only.",
        f'blur-method = "{blur_method}";',
        f"blur-strength = {blur_strength};",
        "blur-background = false;",
        "blur-background-frame = false;",
        "blur-background-fixed = false;",
        "",
    ]

    if caps.supports_rules:
        lines.extend(
            [
                "rules: (",
                "  { match = \"window_type = 'tooltip'\"; fade = true; shadow = false; opacity = 0.95; corner-radius = 8; },",
                "  { match = \"window_type = 'popup_menu' || window_type = 'dropdown_menu'\"; shadow = true; opacity = 0.96; corner-radius = 10; },",
                "  { match = \"window_type = 'desktop' || (_NET_WM_STATE@ *= '_NET_WM_STATE_MAXIMIZED_VERT' && _NET_WM_STATE@ *= '_NET_WM_STATE_MAXIMIZED_HORZ')\"; corner-radius = 0; blur-background = false; },",
                "  { match = \"fullscreen\"; corner-radius = 0; shadow = false; blur-background = false; },",
                "  { match = \"class_g = 'kalios-dynamic-island' || class_g = 'KaliOS-Dynamic-Island'\"; shadow = false; corner-radius = 0; blur-background = " + b(use_blur) + "; fade = true; },",
                "  { match = \"class_g = 'kalios-top-bar' || class_g = 'KaliOS-Top-Bar'\"; shadow = false; corner-radius = 0; blur-background = " + b(use_blur) + "; fade = true; },",
                "  { match = \"class_g = 'kalios-liquid-dock' || class_g = 'KaliOS-Liquid-Dock'\"; shadow = false; corner-radius = 0; blur-background = " + b(use_blur) + "; fade = true; },",
                "  { match = \"class_g = 'kalios-task-view' || class_g = 'KaliOS-Task-View'\"; shadow = false; corner-radius = 0; blur-background = " + b(use_blur) + "; fade = true; },",
                "  { match = \"class_g = 'kalios-control-center' || class_g = 'KaliOS-Control-Center'\"; shadow = false; corner-radius = 0; blur-background = " + b(use_blur) + "; fade = true; },",
                "  { match = \"class_g = 'kalios-status-pill' || class_g = 'KaliOS-Status-Pill'\"; shadow = false; corner-radius = 0; blur-background = " + b(use_blur) + "; fade = true; },",
                "  { match = \"name = 'KaliOS Cursor Overlay'\"; shadow = false; corner-radius = 0; blur-background = false; fade = false; },",
                "  { match = \"window_type = 'dock' || class_g ?= 'Plank'\"; corner-radius = 0; shadow = false; blur-background = false; },",
                "  { match = \"class_g ?= 'Xfce4-notifyd' || class_g ?= 'Notify-osd' || class_g = 'Xfwm4' || _GTK_FRAME_EXTENTS@\"; shadow = false; }",
                ")",
            ]
        )
    else:
        lines.extend(
            [
                "shadow-exclude = [",
                '  "class_g = \'kalios-dynamic-island\'",',
                '  "class_g = \'kalios-top-bar\'",',
                '  "class_g ?= \'Plank\'",',
                '  "class_g ?= \'Xfce4-notifyd\'",',
                '  "class_g = \'Xfwm4\'",',
                '  "_GTK_FRAME_EXTENTS@:c"',
                "];",
            ]
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def backup_existing_picom_config() -> Optional[Path]:
    if not USER_PICOM_CONF.is_file():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"picom.conf.{ts}.bak"
    shutil.copy2(USER_PICOM_CONF, dest)
    return dest


def validate_picom_config(conf_path: Path, timeout: float = 2.5) -> Tuple[bool, str]:
    """Validate Picom config syntax. On active X11 display, tests parsing safely."""
    if not conf_path.is_file():
        return False, f"Config not found: {conf_path}"
    if not shutil.which("picom"):
        return False, "picom binary is not installed"

    # Light structural check when DISPLAY is unavailable.
    text = conf_path.read_text(encoding="utf-8", errors="ignore")
    if "backend" not in text:
        return False, "Missing backend declaration"

    if not os.environ.get("DISPLAY"):
        return True, "Syntax pre-check passed (no active DISPLAY for runtime test)"

    try:
        proc = subprocess.Popen(
            ["picom", "--config", str(conf_path), "--log-level", "warn"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            _, err = proc.communicate(timeout=timeout)
            # If picom exited immediately: either config error OR another compositor owns selection.
            if "another composite manager" in (err or "").lower():
                return True, "Config parsed cleanly (another compositor is already active)"
            if proc.returncode != 0:
                return False, (err or "picom exited with error").strip()
            return True, "Config validated"
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                proc.kill()
            return True, "Picom ran cleanly with config"
    except OSError as exc:
        return False, str(exc)


def _set_xfwm_compositing(enabled: bool) -> bool:
    if not os.environ.get("DISPLAY") or not shutil.which("xfconf-query"):
        return False
    val = "true" if enabled else "false"
    try:
        res = subprocess.run(
            ["xfconf-query", "-c", "xfwm4", "-p", "/general/use_compositing", "-s", val],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2.5,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _picom_running() -> bool:
    try:
        res = subprocess.run(["pgrep", "-x", "picom"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return res.returncode == 0
    except OSError:
        return False


def safe_start_picom(conf_path: Path, restore_xfwm_on_fail: bool = True) -> Tuple[bool, str]:
    """Start Picom safely without conflicting with existing compositors; auto-restore XFWM4 on failure."""
    if not os.environ.get("DISPLAY"):
        return False, "No active DISPLAY; cannot start Picom"
    if not shutil.which("picom"):
        return False, "Picom not installed"
    if _picom_running():
        return True, "Picom is already running"

    # Never disable XFWM4 compositing until we verify no other third-party compositor is active.
    for other in ("compton", "xcompmgr"):
        if subprocess.run(["pgrep", "-x", other], stdout=subprocess.DEVNULL, check=False).returncode == 0:
            return False, f"Another compositor ({other}) is already running; aborting to avoid conflict"

    _set_xfwm_compositing(False)
    time.sleep(0.35)

    try:
        proc = subprocess.Popen(
            ["picom", "--config", str(conf_path), "-b"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        time.sleep(0.9)
        if _picom_running():
            return True, f"Picom started with {conf_path.name}"
        err = (proc.stderr.read() if proc.stderr else "").strip()
    except OSError as exc:
        err = str(exc)

    # Fallback to XRender if primary GLX config failed.
    fallback_conf = PROJECT_ROOT / "compositor" / "picom-xrender.conf"
    if conf_path != fallback_conf and fallback_conf.is_file():
        logger.warning("Picom GLX failed (%s); trying XRender fallback", err)
        try:
            subprocess.Popen(
                ["picom", "--config", str(fallback_conf), "-b"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            time.sleep(0.9)
            if _picom_running():
                return True, "Picom started in XRender fallback mode"
        except OSError:
            pass

    if restore_xfwm_on_fail:
        _set_xfwm_compositing(True)
    return False, f"Picom failed ({err or 'unknown error'}); XFCE compositor restored"


if __name__ == "__main__":
    import argparse
    from core.config_manager import ConfigManager
    from core.panel_sync import DOCK_IPC_SOCKET_PATH, send_socket_cmd
    from core.process_manager import send_ipc
    from core.system_detector import detect_system

    parser = argparse.ArgumentParser(description="KaliOS Picom profile manager")
    parser.add_argument("--profile", choices=tuple(PROFILES.keys()), required=True)
    args = parser.parse_args()

    cfg = ConfigManager()
    apply_profile_to_config(cfg.data, args.profile)
    cfg.save()
    rep = detect_system()
    caps = detect_picom_capabilities(is_vm_or_sw=rep.is_vm_or_sw_gpu)
    gen = generate_picom_config(cfg.data, caps, output_path=GENERATED_PICOM_CONF)
    try:
        USER_PICOM_CONF.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(gen, USER_PICOM_CONF)
    except OSError:
        pass
    ok, msg = restart_picom(gen, restore_xfwm_on_fail=True)
    send_ipc({"action": "reload"})
    send_socket_cmd(DOCK_IPC_SOCKET_PATH, {"action": "reload"})
    print(f"[Profile={args.profile}] ok={ok} | {msg}")
    raise SystemExit(0 if ok else 1)
