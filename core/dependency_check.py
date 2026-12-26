"""Read-only runtime and optional dependency checker for KaliOS Sonoma Edition."""

from __future__ import annotations

import argparse
import importlib
import json
import shutil
import sys
from dataclasses import asdict, dataclass
from typing import List

MIN_PYTHON = (3, 10)


@dataclass(frozen=True)
class DependencyStatus:
    name: str
    kind: str  # "python", "gi", "binary"
    required: bool
    status: str  # "PASS", "WARNING", "FAIL"
    detail: str
    install_hint: str = ""


PYTHON_DEPS = (
    ("gi", True, "python3-gi", "GTK/GLib UI bindings"),
    ("cairo", True, "python3-cairo", "Glassmorphic Cairo rendering"),
    ("psutil", False, "python3-psutil", "Fast CPU/RAM/network telemetry (fallback: /proc)"),
    ("dbus", False, "python3-dbus", "MPRIS2 media & D-Bus integration"),
    ("PIL", False, "python3-pil", "Wallpaper palette extraction"),
    ("evdev", False, "python3-evdev", "3- & 4-finger touchpad gesture daemon"),
)

GI_TYELIBS = (
    ("Gtk", "3.0", True, "gir1.2-gtk-3.0"),
    ("Gdk", "3.0", True, "gir1.2-gtk-3.0"),
    ("GdkPixbuf", "2.0", True, "gir1.2-gdkpixbuf-2.0"),
    ("Wnck", "3.0", False, "gir1.2-wnck-3.0"),
)

BINARY_DEPS = (
    ("xfce4-panel", True, "xfce4-panel", "XFCE desktop reference"),
    ("picom", True, "picom", "Compositor (GLX + dual_kawase blur)"),
    ("xprop", False, "x11-utils", "Top strut reservation"),
    ("wmctrl", False, "wmctrl", "Workspace switching fallback"),
    ("xdotool", False, "xdotool", "Show Desktop fallback"),
    ("import", False, "imagemagick", "Task View window preview thumbnails"),
    ("nmcli", False, "network-manager", "Wi-Fi status & control"),
    ("bluetoothctl", False, "bluez", "Bluetooth status & pairing"),
    ("pactl", False, "pulseaudio-utils", "PipeWire/PulseAudio volume & sinks"),
    ("brightnessctl", False, "brightnessctl", "Backlight brightness slider"),
    ("rfkill", False, "rfkill", "Airplane mode control"),
    ("xfce4-appfinder", False, "xfce4-appfinder", "Standalone app launcher fallback"),
    ("playerctl", False, "playerctl", "Optional MPRIS2 CLI fallback"),
    ("plank", False, "plank", "Optional legacy dock mode (Liquid Dock is default)"),
    ("touchegg", False, "touchegg", "Optional alternative gesture daemon (evdev is default)"),
)


def check_dependencies() -> List[DependencyStatus]:
    results: List[DependencyStatus] = []

    py_ver = sys.version_info[:3]
    py_str = ".".join(str(x) for x in py_ver)
    if sys.version_info[:2] >= MIN_PYTHON:
        results.append(DependencyStatus("python3", "python", True, "PASS", f"v{py_str}"))
    else:
        results.append(
            DependencyStatus(
                "python3",
                "python",
                True,
                "FAIL",
                f"v{py_str} < {MIN_PYTHON[0]}.{MIN_PYTHON[1]}",
                "sudo apt install python3",
            )
        )

    for mod, req, pkg, desc in PYTHON_DEPS:
        try:
            importlib.import_module(mod)
            results.append(DependencyStatus(mod, "python", req, "PASS", desc))
        except ImportError:
            results.append(
                DependencyStatus(
                    mod,
                    "python",
                    req,
                    "FAIL" if req else "WARNING",
                    f"missing ({desc})",
                    f"sudo apt install {pkg}",
                )
            )

    try:
        import gi

        for ns, ver, req, pkg in GI_TYELIBS:
            try:
                gi.require_version(ns, ver)
                importlib.import_module(f"gi.repository.{ns}")
                results.append(DependencyStatus(f"gi:{ns}-{ver}", "gi", req, "PASS", f"{ns} {ver} available"))
            except (ImportError, ValueError):
                results.append(
                    DependencyStatus(
                        f"gi:{ns}-{ver}",
                        "gi",
                        req,
                        "FAIL" if req else "WARNING",
                        "typelib missing",
                        f"sudo apt install {pkg}",
                    )
                )
    except ImportError:
        pass

    for cmd, req, pkg, desc in BINARY_DEPS:
        path = shutil.which(cmd)
        if path:
            results.append(DependencyStatus(cmd, "binary", req, "PASS", path))
        else:
            results.append(
                DependencyStatus(
                    cmd,
                    "binary",
                    req,
                    "FAIL" if req else "WARNING",
                    f"missing ({desc})",
                    f"sudo apt install {pkg}",
                )
            )

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="KaliOS Sonoma read-only dependency checker")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()
    results = check_dependencies()
    fails = [r for r in results if r.status == "FAIL"]
    warns = [r for r in results if r.status == "WARNING"]

    if args.json:
        print(json.dumps({"ok": len(fails) == 0, "fail_count": len(fails), "warning_count": len(warns), "items": [asdict(r) for r in results]}, indent=2))
    else:
        for r in results:
            hint = f"  -> {r.install_hint}" if r.install_hint and r.status != "PASS" else ""
            print(f"[{r.status:<7}] {r.name:<18} {r.detail}{hint}")
        print(f"\nSummary: {len(results) - len(fails) - len(warns)} PASS, {len(warns)} WARNING, {len(fails)} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
