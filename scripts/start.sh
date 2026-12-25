#!/usr/bin/env bash
# KaliOS Sonoma Edition — Safe Launcher
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

if [ -z "${DISPLAY:-}" ]; then
  echo "[ERROR] DISPLAY is not set. Run inside an active XFCE/X11 session." >&2
  exit 1
fi

if [ "$(id -u)" -eq 0 ]; then
  echo "[ERROR] Refusing to run KaliOS Sonoma UI as root. Run as your normal user." >&2
  exit 1
fi

python3 - <<'PY'
from core.config_manager import ConfigManager
from core.process_manager import spawn_module, is_running
from compositor.compatibility import (
    detect_picom_capabilities,
    generate_picom_config,
    safe_start_picom,
)
from core.system_detector import detect_system
import shutil, subprocess

cfg = ConfigManager()
report = detect_system()

if cfg.get("system", "start_picom", True) and cfg.get("effects", "compositor", "picom") == "picom":
    caps = detect_picom_capabilities(is_vm_or_sw=report.is_vm_or_sw_gpu)
    if caps.installed:
        conf = generate_picom_config(cfg.data, caps)
        ok, msg = safe_start_picom(
            conf,
            restore_xfwm_on_fail=bool(cfg.get("system", "restore_xfwm_compositor_on_fail", True)),
        )
        print(f"[Compositor] {msg}")
    else:
        print("[Compositor] Picom not installed; keeping XFCE compositor.")

if cfg.get("dynamic_island", "enabled", True):
    if not is_running("dynamic_island"):
        pid = spawn_module("dynamic_island", "dynamic_island.main")
        print(f"[Dynamic Island] Started (PID {pid})")
    else:
        print("[Dynamic Island] Already running")

if cfg.get("top_bar", "enabled", False):
    if not is_running("top_bar"):
        pid = spawn_module("top_bar", "top_bar.bar")
        print(f"[Top Bar] Started (PID {pid})")

if cfg.get("dock", "enabled", True):
    if cfg.get("dock", "use_liquid_dock", True):
        # Cleanly retire legacy XFCE panel-1 while Liquid Dock is active so panels never collide.
        if cfg.get("dock", "disable_xfce_panel", True) and shutil.which("xfce4-panel"):
            if subprocess.run(["pgrep", "-x", "xfce4-panel"], stdout=subprocess.DEVNULL).returncode == 0:
                subprocess.run(["xfce4-panel", "--quit"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                print("[Panel] Retired legacy xfce4-panel (using KaliOS Liquid Dock)")
        if not is_running("liquid_dock"):
            pid = spawn_module("liquid_dock", "dock.liquid_dock")
            print(f"[Liquid Dock] Started (PID {pid})")
        else:
            print("[Liquid Dock] Already running")
    elif cfg.get("system", "start_plank", True) and shutil.which("plank"):
        if subprocess.run(["pgrep", "-x", "plank"], stdout=subprocess.DEVNULL).returncode != 0:
            subprocess.Popen(["plank"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("[Dock] Started Plank")

if cfg.get("control_center", "enabled", True) and cfg.get("control_center", "show_status_pill", True):
    if not is_running("status_pill"):
        pid = spawn_module("status_pill", "control_center.status_pill")
        print(f"[Status Pill] Started top-right pill (PID {pid})")
    else:
        print("[Status Pill] Already running")

if cfg.get("cursor", "dynamic_scale_enabled", True):
    if not is_running("cursor_scaler"):
        pid = spawn_module("cursor_scaler", "cursor_scaler.shake_cursor")
        print(f"[Cursor Scaler] Started (PID {pid})")
    else:
        print("[Cursor Scaler] Already running")

if cfg.get("system", "preload_overlays", False):
    if cfg.get("task_view", "enabled", True) and not is_running("task_view"):
        pid = spawn_module("task_view", "task_view.main")
        print(f"[Task View] Preloaded (PID {pid})")
    if cfg.get("control_center", "enabled", True) and not is_running("control_center"):
        pid = spawn_module("control_center", "control_center.main")
        print(f"[Control Center] Preloaded (PID {pid})")
else:
    print("[Overlays] On-demand mode (saves ~155 MB RAM; open via Super+Tab / Super+A / Dock / Swipes)")

if cfg.get("gestures", "enabled", True):
    from gestures.gesture_detector import detect_touchpad
    tp = detect_touchpad()
    if tp.evdev_python_installed and tp.readable and tp.supports_multitouch:
        if not is_running("gesture_daemon"):
            pid = spawn_module("gesture_daemon", "gestures.evdev_daemon")
            print(f"[Gestures] Lightweight evdev 3-finger daemon started (PID {pid})")
    else:
        print(f"[Gestures] Hardware backend={tp.recommended_backend} (readable={tp.readable}, evdev={tp.evdev_python_installed}); keyboard shortcuts active.")
PY
