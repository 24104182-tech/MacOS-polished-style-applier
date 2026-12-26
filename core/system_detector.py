"""System environment, hardware, toolkit, and compositor detector."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


def _run_cmd(args: List[str], timeout: float = 3.0) -> Optional[str]:
    """Execute a command safely without shell=True and return stdout or None."""
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
        )
        output = (proc.stdout or "").strip()
        if proc.returncode == 0:
            return output
        return output if output else None
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        return None


@dataclass
class SystemReport:
    os_name: str = "Unknown"
    os_version: str = "Unknown"
    is_kali: bool = False
    kernel: str = "Unknown"
    arch: str = "Unknown"
    session_type: str = "unknown"
    desktop: str = "unknown"
    has_display: bool = False
    xfce_version: str = "unknown"
    is_xfce: bool = False
    picom_installed: bool = False
    picom_version: str = ""
    picom_major: int = 0
    gtk_version: str = "unknown"
    gtk_py_version: str = "none"
    python_version: str = ""
    gpu_info: List[str] = field(default_factory=list)
    is_vm_or_sw_gpu: bool = False
    monitors: List[Dict[str, object]] = field(default_factory=list)
    has_battery: bool = False
    battery_devices: List[str] = field(default_factory=list)
    has_thermal_sensor: bool = False
    audio_backend: str = "none"
    has_network_manager: bool = False
    has_upower: bool = False
    has_mpris_deps: bool = False
    has_plank: bool = False
    has_inter_font: bool = False
    installed_themes: List[str] = field(default_factory=list)
    installed_icons: List[str] = field(default_factory=list)
    available_tools: Dict[str, bool] = field(default_factory=dict)
    python_modules: Dict[str, bool] = field(default_factory=dict)
    xfwm_compositing_enabled: Optional[bool] = None
    running_compositors: List[str] = field(default_factory=list)
    disk_free_mb: int = 0

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)


def parse_os_release(path: Path = Path("/etc/os-release")) -> Dict[str, str]:
    data: Dict[str, str] = {}
    if not path.is_file():
        return data
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def detect_picom_version() -> tuple[bool, str, int]:
    if not shutil.which("picom"):
        return False, "", 0
    out = _run_cmd(["picom", "--version"]) or ""
    match = re.search(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", out)
    major = int(match.group(1)) if match else 0
    return True, out.strip() or "unknown", major


def detect_gtk_version() -> tuple[str, str]:
    """Detect available GTK Python bindings without crashing the caller."""
    script = (
        "import gi\n"
        "for ver in ('3.0', '4.0'):\n"
        "    try:\n"
        "        gi.require_version('Gtk', ver)\n"
        "        from gi.repository import Gtk\n"
        "        print(f'{ver}|{Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}')\n"
        "        break\n"
        "    except Exception:\n"
        "        pass\n"
    )
    out = _run_cmd(["python3", "-c", script], timeout=4.0)
    if out and "|" in out:
        py_ver, lib_ver = out.splitlines()[0].split("|", 1)
        return lib_ver.strip(), py_ver.strip()
    return "unknown", "none"


def detect_monitors() -> List[Dict[str, object]]:
    monitors: List[Dict[str, object]] = []
    if not os.environ.get("DISPLAY"):
        return monitors
    out = _run_cmd(["xrandr", "--query"], timeout=3.0)
    if not out:
        return monitors
    pattern = re.compile(
        r"^(\S+)\s+connected\s+(primary\s+)?(\d+)x(\d+)\+(\d+)\+(\d+)"
    )
    for line in out.splitlines():
        m = pattern.match(line.strip())
        if m:
            monitors.append(
                {
                    "name": m.group(1),
                    "primary": bool(m.group(2)),
                    "width": int(m.group(3)),
                    "height": int(m.group(4)),
                    "x": int(m.group(5)),
                    "y": int(m.group(6)),
                }
            )
    return monitors


def detect_gpu() -> tuple[List[str], bool]:
    out = _run_cmd(["lspci"], timeout=3.0) or ""
    gpus = [
        line.split(": ", 1)[-1].strip()
        for line in out.splitlines()
        if re.search(r"\b(VGA|3D|Display)\b", line, re.IGNORECASE)
    ]
    sw_markers = ("llvmpipe", "vmware", "virtualbox", "qxl", "bochs", "cirrus", "virtio")
    is_sw = any(any(m in g.lower() for m in sw_markers) for g in gpus)
    return gpus, is_sw


def detect_batteries() -> List[str]:
    ps_dir = Path("/sys/class/power_supply")
    if not ps_dir.is_dir():
        return []
    bats: List[str] = []
    for entry in sorted(ps_dir.iterdir()):
        type_file = entry / "type"
        try:
            if type_file.is_file() and type_file.read_text(encoding="utf-8").strip().lower() == "battery":
                bats.append(entry.name)
        except OSError:
            continue
    return bats


def detect_thermal_sensor() -> bool:
    tdir = Path("/sys/class/thermal")
    if tdir.is_dir():
        for entry in tdir.glob("thermal_zone*/temp"):
            try:
                if entry.is_file() and int(entry.read_text(encoding="utf-8").strip()) > 0:
                    return True
            except (OSError, ValueError):
                continue
    return bool(shutil.which("sensors"))


def detect_audio_backend() -> str:
    if shutil.which("wpctl"):
        return "pipewire"
    if shutil.which("pactl"):
        return "pulseaudio"
    return "none"


def list_dirs(candidates: List[Path]) -> List[str]:
    found = set()
    for base in candidates:
        if base.is_dir():
            for child in base.iterdir():
                if child.is_dir() and not child.name.startswith("."):
                    found.add(child.name)
    return sorted(found)


def detect_xfwm_compositing() -> Optional[bool]:
    if not os.environ.get("DISPLAY") or not shutil.which("xfconf-query"):
        return None
    out = _run_cmd(["xfconf-query", "-c", "xfwm4", "-p", "/general/use_compositing"])
    if out is None:
        return None
    low = out.strip().lower()
    if low == "true":
        return True
    if low == "false":
        return False
    return None


def detect_running_compositors() -> List[str]:
    running: List[str] = []
    for proc_name in ("picom", "compton", "xcompmgr", "kwin_x11"):
        if _run_cmd(["pgrep", "-x", proc_name]):
            running.append(proc_name)
    return running


def detect_xfce_version() -> str:
    # Prefer dpkg-query when DISPLAY is unset so we still get accurate version.
    dpkg_out = _run_cmd(["dpkg-query", "-W", "-f=${Version}", "xfce4-panel"])
    if dpkg_out:
        return dpkg_out.strip()
    if os.environ.get("DISPLAY") and shutil.which("xfce4-panel"):
        out = _run_cmd(["xfce4-panel", "--version"]) or ""
        m = re.search(r"(\d+\.\d+(?:\.\d+)?)", out)
        if m:
            return m.group(1)
    return "unknown"


def detect_disk_free_mb(path: Path = Path.home()) -> int:
    try:
        st = os.statvfs(str(path))
        return int((st.f_bavail * st.f_frsize) / (1024 * 1024))
    except OSError:
        return 0


def detect_inter_font() -> bool:
    out = _run_cmd(["fc-match", "Inter"])
    return bool(out and "inter" in out.lower())


def detect_python_modules() -> Dict[str, bool]:
    modules = ["gi", "cairo", "psutil", "dbus", "PIL"]
    result: Dict[str, bool] = {}
    for mod in modules:
        try:
            __import__(mod)
            result[mod] = True
        except ImportError:
            result[mod] = False
    return result


def detect_system() -> SystemReport:
    """Collect a comprehensive snapshot of the host system."""
    import platform
    import sys

    os_rel = parse_os_release()
    os_name = os_rel.get("PRETTY_NAME") or os_rel.get("NAME") or "Linux"
    os_version = os_rel.get("VERSION_ID", "unknown")
    is_kali = os_rel.get("ID", "").lower() == "kali" or "kali" in os_name.lower()

    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "") or os.environ.get("DESKTOP_SESSION", "")
    xfce_ver = detect_xfce_version()
    is_xfce = "xfce" in desktop.lower() or xfce_ver != "unknown"

    picom_ok, picom_ver, picom_major = detect_picom_version()
    gtk_lib_ver, gtk_py_ver = detect_gtk_version()
    gpus, is_sw_gpu = detect_gpu()
    bats = detect_batteries()

    tool_names = [
        "picom",
        "plank",
        "nmcli",
        "pactl",
        "wpctl",
        "upower",
        "gdbus",
        "playerctl",
        "xdotool",
        "xrandr",
        "xprop",
        "xfconf-query",
        "sensors",
        "notify-send",
        "git",
        "curl",
        "Xvfb",
        "import",
    ]
    tools = {name: shutil.which(name) is not None for name in tool_names}
    py_mods = detect_python_modules()

    themes = list_dirs(
        [
            Path("/usr/share/themes"),
            Path.home() / ".themes",
            Path.home() / ".local" / "share" / "themes",
        ]
    )
    icons = list_dirs(
        [
            Path("/usr/share/icons"),
            Path.home() / ".icons",
            Path.home() / ".local" / "share" / "icons",
        ]
    )

    return SystemReport(
        os_name=os_name,
        os_version=os_version,
        is_kali=is_kali,
        kernel=platform.release(),
        arch=platform.machine(),
        session_type=os.environ.get("XDG_SESSION_TYPE", "unknown"),
        desktop=desktop or "unknown",
        has_display=bool(os.environ.get("DISPLAY")),
        xfce_version=xfce_ver,
        is_xfce=is_xfce,
        picom_installed=picom_ok,
        picom_version=picom_ver,
        picom_major=picom_major,
        gtk_version=gtk_lib_ver,
        gtk_py_version=gtk_py_ver,
        python_version=sys.version.split()[0],
        gpu_info=gpus,
        is_vm_or_sw_gpu=is_sw_gpu,
        monitors=detect_monitors(),
        has_battery=len(bats) > 0,
        battery_devices=bats,
        has_thermal_sensor=detect_thermal_sensor(),
        audio_backend=detect_audio_backend(),
        has_network_manager=tools["nmcli"],
        has_upower=tools["upower"],
        has_mpris_deps=py_mods.get("dbus", False) or tools["gdbus"] or tools["playerctl"],
        has_plank=tools["plank"],
        has_inter_font=detect_inter_font(),
        installed_themes=themes,
        installed_icons=icons,
        available_tools=tools,
        python_modules=py_mods,
        xfwm_compositing_enabled=detect_xfwm_compositing(),
        running_compositors=detect_running_compositors(),
        disk_free_mb=detect_disk_free_mb(),
    )


def format_report(report: SystemReport) -> str:
    """Format a readable CLI summary of the detected system."""
    lines = [
        "KaliOS Sonoma Edition — System Detection Report",
        "=" * 50,
        f"OS:            {report.os_name} (Kali={report.is_kali})",
        f"Kernel/Arch:   {report.kernel} / {report.arch}",
        f"Session:       {report.session_type} | Desktop: {report.desktop} | DISPLAY={report.has_display}",
        f"XFCE Version:  {report.xfce_version}",
        f"Python:        {report.python_version}",
        f"GTK:           {report.gtk_version} (GI bindings: {report.gtk_py_version})",
        f"Picom:         {report.picom_version if report.picom_installed else 'Not installed'} (major={report.picom_major})",
        f"GPU:           {', '.join(report.gpu_info) or 'Unknown'} (SW/VM={report.is_vm_or_sw_gpu})",
        f"Monitors:      {len(report.monitors)} detected",
        f"Battery:       {', '.join(report.battery_devices) if report.has_battery else 'None (desktop/AC)'}",
        f"Thermal:       {'Available' if report.has_thermal_sensor else 'Unavailable'}",
        f"Audio Backend: {report.audio_backend}",
        f"Plank Dock:    {'Installed' if report.has_plank else 'Missing'}",
        f"Inter Font:    {'Installed' if report.has_inter_font else 'Missing'}",
        f"Compositors:   {', '.join(report.running_compositors) or 'None running'} (xfwm compositing={report.xfwm_compositing_enabled})",
        f"Disk Free:     {report.disk_free_mb} MB",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    import sys

    rep = detect_system()
    if "--json" in sys.argv:
        print(rep.to_json())
    else:
        print(format_report(rep))
