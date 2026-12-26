"""Network status and throughput monitor (never reads or exposes Wi-Fi passwords)."""

from __future__ import annotations

import shutil
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    import psutil  # type: ignore
except ImportError:
    psutil = None


@dataclass
class NetworkStats:
    connected: bool = False
    connection_type: str = "offline"  # wifi, ethernet, vpn, offline
    interface: str = ""
    ssid: str = ""
    signal_percent: Optional[int] = None
    ip_address: str = ""
    rx_bytes_per_sec: float = 0.0
    tx_bytes_per_sec: float = 0.0


def format_speed(bytes_per_sec: float) -> str:
    if bytes_per_sec < 1024:
        return f"{bytes_per_sec:.0f} B/s"
    kb = bytes_per_sec / 1024.0
    if kb < 1024:
        return f"{kb:.1f} KB/s"
    mb = kb / 1024.0
    return f"{mb:.2f} MB/s"


class NetworkMonitor:
    """Tracks active interface, Wi-Fi SSID/signal, local IP, and RX/TX speeds."""

    def __init__(self) -> None:
        self._has_nmcli = shutil.which("nmcli") is not None
        self._last_rx = 0
        self._last_tx = 0
        self._last_ts = 0.0
        self._last_iface = ""

    def _read_proc_net_dev(self) -> tuple[int, int, str]:
        rx_total = 0
        tx_total = 0
        best_iface = ""
        best_bytes = -1
        try:
            lines = Path("/proc/net/dev").read_text(encoding="utf-8").splitlines()[2:]
        except OSError:
            return 0, 0, ""
        for line in lines:
            if ":" not in line:
                continue
            iface, rest = line.split(":", 1)
            iface = iface.strip()
            if iface == "lo":
                continue
            cols = rest.split()
            if len(cols) < 10:
                continue
            try:
                rx, tx = int(cols[0]), int(cols[8])
            except ValueError:
                continue
            rx_total += rx
            tx_total += tx
            if rx + tx > best_bytes:
                best_bytes = rx + tx
                best_iface = iface
        return rx_total, tx_total, best_iface

    def _query_nmcli(self) -> tuple[str, str, str, Optional[int]]:
        """Return (type, interface, ssid, signal) without touching secrets."""
        if not self._has_nmcli:
            return "", "", "", None
        # Check active devices safely.
        try:
            res = subprocess.run(
                ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.5,
                check=False,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    parts = line.split(":")
                    if len(parts) < 4:
                        continue
                    dev, dtype, state, conn = parts[0], parts[1], parts[2], parts[3]
                    if state != "connected" or dtype == "loopback":
                        continue
                    if dtype == "wifi":
                        sig = self._query_wifi_signal()
                        return "wifi", dev, conn, sig
                    if dtype == "ethernet":
                        return "ethernet", dev, conn, None
                    if dtype in ("tun", "wireguard", "vpn"):
                        return "vpn", dev, conn, None
        except (OSError, subprocess.SubprocessError):
            pass
        return "", "", "", None

    def _query_wifi_signal(self) -> Optional[int]:
        if not self._has_nmcli:
            return None
        try:
            res = subprocess.run(
                ["nmcli", "-t", "-f", "ACTIVE,SIGNAL", "device", "wifi", "list", "--rescan", "no"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.5,
                check=False,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    if line.startswith("yes:"):
                        val = line.split(":", 1)[1].strip()
                        if val.isdigit():
                            return max(0, min(100, int(val)))
        except (OSError, subprocess.SubprocessError):
            pass
        return None

    @staticmethod
    def _get_iface_ip(iface: str) -> str:
        if psutil is not None and iface:
            try:
                addrs = psutil.net_if_addrs().get(iface, [])
                for addr in addrs:
                    if getattr(addr, "family", None) == socket.AF_INET and addr.address:
                        return addr.address
            except (OSError, ValueError, RuntimeError):
                pass
        if psutil is not None:
            try:
                for name, addrs in psutil.net_if_addrs().items():
                    if name == "lo":
                        continue
                    for addr in addrs:
                        if getattr(addr, "family", None) == socket.AF_INET and addr.address and not addr.address.startswith("127."):
                            return addr.address
            except (OSError, ValueError, RuntimeError):
                pass
        return ""

    def read(self) -> NetworkStats:
        stats = NetworkStats()
        now = time.monotonic()

        rx_bytes, tx_bytes, fallback_iface = self._read_proc_net_dev()
        if self._last_ts > 0 and now > self._last_ts:
            dt = now - self._last_ts
            stats.rx_bytes_per_sec = max(0.0, (rx_bytes - self._last_rx) / dt)
            stats.tx_bytes_per_sec = max(0.0, (tx_bytes - self._last_tx) / dt)
        self._last_rx, self._last_tx, self._last_ts = rx_bytes, tx_bytes, now

        ctype, iface, ssid, signal = self._query_nmcli()
        if ctype:
            stats.connected = True
            stats.connection_type = ctype
            stats.interface = iface
            stats.ssid = ssid
            stats.signal_percent = signal
            stats.ip_address = self._get_iface_ip(iface)
        else:
            ip = self._get_iface_ip(fallback_iface)
            if ip:
                stats.connected = True
                stats.interface = fallback_iface
                stats.ip_address = ip
                stats.connection_type = "wifi" if fallback_iface.startswith(("wl", "wlan")) else "ethernet"
            else:
                stats.connected = False
                stats.connection_type = "offline"
                stats.interface = fallback_iface
        return stats
