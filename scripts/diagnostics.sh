#!/usr/bin/env bash
# KaliOS Sonoma Edition — System & Runtime Diagnostics Tool
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

python3 - <<'PY'
import os
from core.system_detector import detect_system, format_report
from core.config_manager import ConfigManager
from core.process_manager import is_running, send_ipc
from core.autostart_manager import status as autostart_status
from compositor.compatibility import detect_picom_capabilities, validate_picom_config
from dynamic_island.system_monitor import SystemMonitor
from dynamic_island.network_monitor import NetworkMonitor, format_speed
from dynamic_island.battery_monitor import BatteryMonitor
from dynamic_island.audio_monitor import AudioMonitor
from dynamic_island.media_monitor import MediaMonitor
from core import PROJECT_ROOT

print(format_report(detect_system()))
print("\n--- Config Validation ---")
cfg = ConfigManager()
print(f"Active config: {cfg.path}")
print(f"Warnings:      {len(cfg.warnings)}")
for w in cfg.warnings:
    print(f"  - {w}")

print("\n--- Picom Capabilities ---")
caps = detect_picom_capabilities()
print(f"Version={caps.version} | Rules={caps.supports_rules} | DualKawase={caps.supports_dual_kawase} | CornerRadius={caps.supports_corner_radius} | Recommended={caps.recommended_backend}")
ok, msg = validate_picom_config(PROJECT_ROOT / "compositor" / "picom.conf")
print(f"picom.conf valid: {ok} ({msg})")
ok_xr, msg_xr = validate_picom_config(PROJECT_ROOT / "compositor" / "picom-xrender.conf")
print(f"picom-xrender.conf valid: {ok_xr} ({msg_xr})")

print("\n--- Live Monitors ---")
sys_s = SystemMonitor().read()
print(f"System:  CPU={sys_s.cpu_percent:.1f}% ({sys_s.cpu_cores} cores) | RAM={sys_s.ram_percent:.1f}% ({sys_s.ram_used_gb:.2f}/{sys_s.ram_total_gb:.2f} GB) | Disk={sys_s.disk_percent:.1f}% | Temp={sys_s.cpu_temp_c}")
net_s = NetworkMonitor().read()
print(f"Network: Connected={net_s.connected} ({net_s.connection_type}) | Iface={net_s.interface or 'none'} | IP={net_s.ip_address or 'none'} | RX={format_speed(net_s.rx_bytes_per_sec)} TX={format_speed(net_s.tx_bytes_per_sec)}")
bat_s = BatteryMonitor().read()
print(f"Battery: Present={bat_s.present} | {bat_s.percent:.0f}% | Status={bat_s.status} | ETA={bat_s.time_remaining_str or 'N/A'}")
aud_s = AudioMonitor().read()
print(f"Audio:   Available={aud_s.available} | Backend={aud_s.backend} | Vol={aud_s.volume_percent}% | Muted={aud_s.muted} | Dev={aud_s.output_device}")
med_s = MediaMonitor().read()
print(f"Media:   Available={med_s.available} | Status={med_s.status} | Player={med_s.player_name or 'none'}")

print("\n--- Processes & Autostart ---")
print(f"Dynamic Island running: {is_running('dynamic_island')}")
print(f"Top Bar running:        {is_running('top_bar')}")
print(f"Autostart:              {autostart_status()}")
ipc = send_ipc({"action": "status"})
print(f"IPC Status:             {ipc if ipc else 'not running'}")
print(f"DISPLAY:                {os.environ.get('DISPLAY', 'unset')}")
PY
