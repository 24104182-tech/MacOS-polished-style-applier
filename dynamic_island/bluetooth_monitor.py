"""Bluetooth status monitor and toggle helper using bluetoothctl (safe fallback)."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass


@dataclass
class BluetoothStats:
    available: bool = False
    powered: bool = False
    connected_device: str = ""


class BluetoothMonitor:
    """Queries Bluetooth adapter power state and connected device name safely."""

    def __init__(self) -> None:
        self._has_btctl = shutil.which("bluetoothctl") is not None

    def _run(self, args: list[str], timeout: float = 1.5) -> tuple[int, str]:
        if not self._has_btctl:
            return 1, ""
        try:
            res = subprocess.run(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=timeout,
                check=False,
            )
            return res.returncode, (res.stdout or "").strip()
        except (OSError, subprocess.SubprocessError):
            return 1, ""

    def read(self) -> BluetoothStats:
        if not self._has_btctl:
            return BluetoothStats(available=False)
        rc, out = self._run(["bluetoothctl", "show"])
        if rc != 0 or not out:
            return BluetoothStats(available=False)
        powered = "Powered: yes" in out
        conn = ""
        if powered:
            rc_d, out_d = self._run(["bluetoothctl", "devices", "Connected"])
            if rc_d == 0 and out_d:
                first = out_d.splitlines()[0].strip()
                parts = first.split(" ", 2)
                if len(parts) >= 3:
                    conn = parts[2].strip()
        return BluetoothStats(available=True, powered=powered, connected_device=conn)

    def set_powered(self, on: bool) -> bool:
        rc, _ = self._run(["bluetoothctl", "power", "on" if on else "off"], timeout=2.5)
        return rc == 0

    def toggle(self) -> bool:
        cur = self.read()
        if not cur.available:
            return False
        return self.set_powered(not cur.powered)
