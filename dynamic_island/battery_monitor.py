"""Battery and power supply monitor using sysfs with UPower fallback."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class BatteryStats:
    present: bool = False
    percent: float = 0.0
    status: str = "Unknown"  # Charging, Discharging, Full, Not charging, Desktop
    charging: bool = False
    plugged_in: bool = False
    time_remaining_str: str = ""
    device_name: str = ""


class BatteryMonitor:
    """Monitors battery percentage, charging status, and estimated remaining time."""

    def __init__(self) -> None:
        self._bat_dir: Optional[Path] = self._find_battery()
        self._ac_online_file: Optional[Path] = self._find_ac()
        self._has_upower = shutil.which("upower") is not None

    @staticmethod
    def _find_battery() -> Optional[Path]:
        base = Path("/sys/class/power_supply")
        if not base.is_dir():
            return None
        for entry in sorted(base.iterdir()):
            tfile = entry / "type"
            try:
                if tfile.is_file() and tfile.read_text(encoding="utf-8").strip().lower() == "battery":
                    return entry
            except OSError:
                continue
        return None

    @staticmethod
    def _find_ac() -> Optional[Path]:
        base = Path("/sys/class/power_supply")
        if not base.is_dir():
            return None
        for entry in sorted(base.iterdir()):
            tfile = entry / "type"
            online = entry / "online"
            try:
                if tfile.is_file() and tfile.read_text(encoding="utf-8").strip().lower() in ("mains", "usb") and online.is_file():
                    return online
            except OSError:
                continue
        return None

    @staticmethod
    def _read_text(path: Path) -> Optional[str]:
        try:
            if path.is_file():
                val = path.read_text(encoding="utf-8").strip()
                return val if val else None
        except OSError:
            return None
        return None

    @staticmethod
    def _read_int(path: Path) -> Optional[int]:
        raw = BatteryMonitor._read_text(path)
        if raw is None:
            return None
        try:
            return int(raw)
        except ValueError:
            return None

    def _estimate_time_sysfs(self, bat: Path, status: str) -> str:
        energy_now = self._read_int(bat / "energy_now")
        energy_full = self._read_int(bat / "energy_full")
        power_now = self._read_int(bat / "power_now")
        if energy_now is not None and power_now and power_now > 0:
            if status == "Discharging":
                hours = energy_now / power_now
            elif status == "Charging" and energy_full and energy_full > energy_now:
                hours = (energy_full - energy_now) / power_now
            else:
                return ""
            return self._fmt_hours(hours)

        charge_now = self._read_int(bat / "charge_now")
        charge_full = self._read_int(bat / "charge_full")
        current_now = self._read_int(bat / "current_now")
        if charge_now is not None and current_now and current_now > 0:
            if status == "Discharging":
                hours = charge_now / current_now
            elif status == "Charging" and charge_full and charge_full > charge_now:
                hours = (charge_full - charge_now) / current_now
            else:
                return ""
            return self._fmt_hours(hours)
        return ""

    @staticmethod
    def _fmt_hours(hours: float) -> str:
        if hours <= 0 or hours > 72:
            return ""
        total_min = int(round(hours * 60))
        h, m = divmod(total_min, 60)
        if h > 0:
            return f"{h}h {m:02d}m"
        return f"{m}m"

    def _query_upower_eta(self, dev_name: str) -> str:
        if not self._has_upower:
            return ""
        try:
            res = subprocess.run(
                ["upower", "-i", f"/org/freedesktop/UPower/devices/battery_{dev_name}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.5,
                check=False,
            )
            if res.returncode != 0:
                return ""
            m = re.search(r"time to (?:empty|full):\s*([^\n]+)", res.stdout, re.IGNORECASE)
            if m:
                return m.group(1).strip()
        except (OSError, subprocess.SubprocessError):
            pass
        return ""

    def read(self) -> BatteryStats:
        if self._bat_dir is None or not self._bat_dir.exists():
            return BatteryStats(present=False, status="Desktop", plugged_in=True)

        cap = self._read_int(self._bat_dir / "capacity")
        if cap is None:
            now_v = self._read_int(self._bat_dir / "energy_now") or self._read_int(self._bat_dir / "charge_now")
            full_v = self._read_int(self._bat_dir / "energy_full") or self._read_int(self._bat_dir / "charge_full")
            cap = int(round((now_v / full_v) * 100)) if (now_v is not None and full_v and full_v > 0) else 0
        cap = max(0, min(100, cap))

        status = self._read_text(self._bat_dir / "status") or "Unknown"
        ac_val = self._read_text(self._ac_online_file) if self._ac_online_file else None
        plugged = (ac_val == "1") or status in ("Charging", "Full", "Not charging")
        charging = status == "Charging"

        eta = self._estimate_time_sysfs(self._bat_dir, status)
        if not eta and status in ("Charging", "Discharging"):
            eta = self._query_upower_eta(self._bat_dir.name)

        return BatteryStats(
            present=True,
            percent=float(cap),
            status=status,
            charging=charging,
            plugged_in=plugged,
            time_remaining_str=eta,
            device_name=self._bat_dir.name,
        )
