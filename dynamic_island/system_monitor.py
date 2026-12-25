"""Low-overhead CPU, RAM, Disk, and thermal monitoring via /proc, psutil, and sysfs."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Deque, List, Optional

try:
    import psutil  # type: ignore
except ImportError:
    psutil = None


@dataclass
class SystemStats:
    cpu_percent: float = 0.0
    cpu_cores: int = 1
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    disk_percent: float = 0.0
    disk_used_gb: float = 0.0
    disk_total_gb: float = 0.0
    cpu_temp_c: Optional[float] = None
    load_avg_1m: float = 0.0
    cpu_history: List[float] = field(default_factory=list)
    ram_history: List[float] = field(default_factory=list)


class SystemMonitor:
    """Monitors CPU, RAM, disk usage, and CPU temperature with rolling history."""

    def __init__(self, history_len: int = 36) -> None:
        self._history_len = history_len
        self._cpu_hist: Deque[float] = deque([0.0] * history_len, maxlen=history_len)
        self._ram_hist: Deque[float] = deque([0.0] * history_len, maxlen=history_len)
        self._prev_total: int = 0
        self._prev_idle: int = 0
        self._thermal_path: Optional[Path] = self._find_thermal_zone()
        if psutil is not None:
            try:
                psutil.cpu_percent(interval=None)
            except (OSError, ValueError, RuntimeError):
                pass
        else:
            self._read_proc_stat_cpu()

    @staticmethod
    def _find_thermal_zone() -> Optional[Path]:
        tdir = Path("/sys/class/thermal")
        if not tdir.is_dir():
            return None
        preferred = ("x86_pkg_temp", "coretemp", "k10temp", "cpu_thermal", "soc_thermal", "acpitz")
        candidates: List[tuple[int, Path]] = []
        for zone in tdir.glob("thermal_zone*"):
            temp_file = zone / "temp"
            type_file = zone / "type"
            if not temp_file.is_file():
                continue
            try:
                val = int(temp_file.read_text(encoding="utf-8").strip())
                if val <= 0 or val > 150000:
                    continue
                ztype = type_file.read_text(encoding="utf-8").strip().lower() if type_file.is_file() else ""
                rank = next((i for i, p in enumerate(preferred) if p in ztype), len(preferred))
                candidates.append((rank, temp_file))
            except (OSError, ValueError):
                continue
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    def _read_proc_stat_cpu(self) -> float:
        try:
            first = Path("/proc/stat").read_text(encoding="utf-8").splitlines()[0]
            parts = [int(x) for x in first.split()[1:]]
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            total = sum(parts)
            dt = total - self._prev_total
            di = idle - self._prev_idle
            self._prev_total, self._prev_idle = total, idle
            if dt <= 0:
                return 0.0
            return max(0.0, min(100.0, (1.0 - di / dt) * 100.0))
        except (OSError, ValueError, IndexError):
            return 0.0

    def _read_proc_meminfo(self) -> tuple[float, float, float]:
        info: dict[str, int] = {}
        try:
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    nums = v.strip().split()
                    if nums and nums[0].isdigit():
                        info[k.strip()] = int(nums[0])  # KiB
        except OSError:
            return 0.0, 0.0, 0.0
        total_kb = info.get("MemTotal", 0)
        avail_kb = info.get("MemAvailable", info.get("MemFree", 0))
        if total_kb <= 0:
            return 0.0, 0.0, 0.0
        used_kb = max(0, total_kb - avail_kb)
        return (
            (used_kb / total_kb) * 100.0,
            used_kb / (1024 * 1024),
            total_kb / (1024 * 1024),
        )

    def _read_cpu_temp(self) -> Optional[float]:
        if self._thermal_path is not None:
            try:
                raw = int(self._thermal_path.read_text(encoding="utf-8").strip())
                if 0 < raw < 150000:
                    return round(raw / 1000.0, 1)
            except (OSError, ValueError):
                pass
        if psutil is not None and hasattr(psutil, "sensors_temperatures"):
            try:
                temps = psutil.sensors_temperatures() or {}
                for chip in ("coretemp", "k10temp", "cpu_thermal", "acpitz"):
                    if chip in temps and temps[chip]:
                        return round(float(temps[chip][0].current), 1)
                for entries in temps.values():
                    if entries and entries[0].current > 0:
                        return round(float(entries[0].current), 1)
            except (OSError, AttributeError, ValueError, RuntimeError):
                pass
        if shutil.which("sensors"):
            try:
                out = subprocess.run(
                    ["sensors"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=1.5,
                    check=False,
                ).stdout
                m = re.search(r"(?:Package id 0|Tctl|Core 0|temp1):\s*\+?([\d.]+)\s*°?C", out)
                if m:
                    return round(float(m.group(1)), 1)
            except (OSError, subprocess.SubprocessError, ValueError):
                pass
        return None

    def read(self) -> SystemStats:
        stats = SystemStats()
        stats.cpu_cores = os.cpu_count() or 1
        try:
            stats.load_avg_1m = round(os.getloadavg()[0], 2)
        except OSError:
            stats.load_avg_1m = 0.0

        if psutil is not None:
            try:
                stats.cpu_percent = round(float(psutil.cpu_percent(interval=None)), 1)
            except (OSError, ValueError, RuntimeError):
                stats.cpu_percent = round(self._read_proc_stat_cpu(), 1)
            try:
                vm = psutil.virtual_memory()
                stats.ram_percent = round(float(vm.percent), 1)
                stats.ram_used_gb = round(vm.used / (1024 ** 3), 2)
                stats.ram_total_gb = round(vm.total / (1024 ** 3), 2)
            except (OSError, ValueError, RuntimeError):
                p, u, t = self._read_proc_meminfo()
                stats.ram_percent, stats.ram_used_gb, stats.ram_total_gb = round(p, 1), round(u, 2), round(t, 2)
            try:
                du = psutil.disk_usage("/")
                stats.disk_percent = round(float(du.percent), 1)
                stats.disk_used_gb = round(du.used / (1024 ** 3), 1)
                stats.disk_total_gb = round(du.total / (1024 ** 3), 1)
            except (OSError, ValueError, RuntimeError):
                pass
        else:
            stats.cpu_percent = round(self._read_proc_stat_cpu(), 1)
            p, u, t = self._read_proc_meminfo()
            stats.ram_percent, stats.ram_used_gb, stats.ram_total_gb = round(p, 1), round(u, 2), round(t, 2)
            try:
                st = os.statvfs("/")
                total = st.f_blocks * st.f_frsize
                avail = st.f_bavail * st.f_frsize
                used = max(0, total - avail)
                stats.disk_total_gb = round(total / (1024 ** 3), 1)
                stats.disk_used_gb = round(used / (1024 ** 3), 1)
                stats.disk_percent = round((used / total) * 100.0, 1) if total > 0 else 0.0
            except OSError:
                pass

        stats.cpu_temp_c = self._read_cpu_temp()
        self._cpu_hist.append(stats.cpu_percent)
        self._ram_hist.append(stats.ram_percent)
        stats.cpu_history = list(self._cpu_hist)
        stats.ram_history = list(self._ram_hist)
        return stats
