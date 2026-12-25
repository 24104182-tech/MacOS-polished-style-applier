"""NetworkManager Wi-Fi controller via nmcli (never logs or exposes passwords)."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import List


@dataclass
class WifiNetwork:
    ssid: str
    signal: int
    security: str
    active: bool


class WifiController:
    def __init__(self) -> None:
        self._has_nmcli = shutil.which("nmcli") is not None

    def _run(self, args: list[str], timeout: float = 4.0) -> tuple[int, str]:
        if not self._has_nmcli:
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

    def is_enabled(self) -> bool:
        rc, out = self._run(["nmcli", "radio", "wifi"])
        return rc == 0 and out.strip().lower() == "enabled"

    def set_enabled(self, enabled: bool) -> bool:
        rc, _ = self._run(["nmcli", "radio", "wifi", "on" if enabled else "off"])
        return rc == 0

    def toggle(self) -> bool:
        return self.set_enabled(not self.is_enabled())

    def current_ssid(self) -> str:
        rc, out = self._run(["nmcli", "-t", "-f", "ACTIVE,SSID", "device", "wifi", "list", "--rescan", "no"])
        if rc == 0:
            for line in out.splitlines():
                if line.startswith("yes:"):
                    return line.split(":", 1)[1].strip()
        return ""

    def list_networks(self, rescan: bool = False) -> List[WifiNetwork]:
        args = ["nmcli", "-t", "-f", "ACTIVE,SIGNAL,SECURITY,SSID", "device", "wifi", "list"]
        if not rescan:
            args.extend(["--rescan", "no"])
        rc, out = self._run(args, timeout=6.0 if rescan else 3.0)
        if rc != 0:
            return []
        seen = set()
        nets: List[WifiNetwork] = []
        for line in out.splitlines():
            parts = line.split(":", 3)
            if len(parts) < 4:
                continue
            active = parts[0].strip().lower() == "yes"
            sig = int(parts[1]) if parts[1].strip().isdigit() else 0
            sec = parts[2].strip() or "Open"
            ssid = parts[3].strip()
            if not ssid or ssid in seen:
                continue
            seen.add(ssid)
            nets.append(WifiNetwork(ssid=ssid, signal=sig, security=sec, active=active))
        nets.sort(key=lambda n: (not n.active, -n.signal, n.ssid.lower()))
        return nets

    def connect(self, ssid: str) -> bool:
        if not ssid:
            return False
        rc, _ = self._run(["nmcli", "device", "wifi", "connect", ssid], timeout=12.0)
        return rc == 0

    def disconnect_active(self) -> bool:
        rc, out = self._run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device", "status"])
        if rc != 0:
            return False
        for line in out.splitlines():
            parts = line.split(":")
            if len(parts) >= 3 and parts[1] == "wifi" and parts[2] == "connected":
                rc2, _ = self._run(["nmcli", "device", "disconnect", parts[0]])
                return rc2 == 0
        return False
