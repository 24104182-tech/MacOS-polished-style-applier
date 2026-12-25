"""BlueZ Bluetooth controller via bluetoothctl."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import List


@dataclass
class BtDevice:
    mac: str
    name: str
    connected: bool
    paired: bool


class BluetoothController:
    def __init__(self) -> None:
        self._has_bt = shutil.which("bluetoothctl") is not None

    def _run(self, args: list[str], timeout: float = 3.0) -> tuple[int, str]:
        if not self._has_bt:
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

    def is_available(self) -> bool:
        rc, out = self._run(["bluetoothctl", "show"])
        return rc == 0 and bool(out)

    def is_powered(self) -> bool:
        rc, out = self._run(["bluetoothctl", "show"])
        return rc == 0 and "Powered: yes" in out

    def set_powered(self, on: bool) -> bool:
        rc, _ = self._run(["bluetoothctl", "power", "on" if on else "off"])
        return rc == 0

    def toggle(self) -> bool:
        return self.set_powered(not self.is_powered())

    def list_devices(self) -> List[BtDevice]:
        _, conn_out = self._run(["bluetoothctl", "devices", "Connected"])
        connected_macs = {
            line.split()[1] for line in conn_out.splitlines() if len(line.split()) >= 2
        }
        rc, out = self._run(["bluetoothctl", "devices", "Paired"])
        if rc != 0:
            return []
        devices: List[BtDevice] = []
        for line in out.splitlines():
            parts = line.split(" ", 2)
            if len(parts) < 3:
                continue
            mac, name = parts[1].strip(), parts[2].strip()
            devices.append(BtDevice(mac=mac, name=name, connected=(mac in connected_macs), paired=True))
        devices.sort(key=lambda d: (not d.connected, d.name.lower()))
        return devices

    def connect(self, mac: str) -> bool:
        rc, _ = self._run(["bluetoothctl", "connect", mac], timeout=8.0)
        return rc == 0

    def disconnect(self, mac: str) -> bool:
        rc, _ = self._run(["bluetoothctl", "disconnect", mac], timeout=5.0)
        return rc == 0
