#!/usr/bin/env bash
# KaliOS Sonoma Edition — Live CPU & RAM Performance Snapshot
set -euo pipefail
echo "=== CPU / LOAD / TEMP ==="
uptime
for f in /sys/class/thermal/thermal_zone*/temp; do
  [ -r "$f" ] && echo "  $(cat "$(dirname "$f")/type"): $(( $(cat "$f") / 1000 ))°C"
done
echo "=== MEMORY ==="
free -h
echo "=== KALIOS STACK ==="
ps -eo pid,pcpu,pmem,rss,args --sort=-rss | grep -E "PID|picom|dynamic_island|liquid_dock|cursor_scaler|task_view|control_center|evdev_daemon|gesture_manager" | grep -v grep
ps -eo pcpu,rss,args | grep -E "picom|dynamic_island|liquid_dock|cursor_scaler|task_view|control_center|evdev_daemon|gesture_manager" | grep -v grep | awk '{cpu+=$1; rss+=$2; n+=1} END {printf "TOTAL: %d processes | %.1f%% CPU | %.1f MB RSS\n", n, cpu, rss/1024}'
