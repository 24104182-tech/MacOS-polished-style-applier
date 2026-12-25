#!/usr/bin/env bash
# KaliOS Sonoma Edition — Safe XFCE Window Manager styling helper
set -euo pipefail

if [ -z "${DISPLAY:-}" ]; then
  echo "[WARN] No active DISPLAY; skipping live xfconf updates."
  exit 0
fi

FONT_FAMILY="${1:-Inter}"
FONT_SIZE="${2:-10}"

xfconf-query -c xfwm4 -p /general/button_layout -n -t string -s "O|HMC"
xfconf-query -c xsettings -p /Gtk/DecorationLayout -n -t string -s "menu:minimize,maximize,close"
xfconf-query -c xfwm4 -p /general/title_font -n -t string -s "${FONT_FAMILY} Medium ${FONT_SIZE}"
xfconf-query -c xfwm4 -p /general/title_alignment -n -t string -s "left"
xfconf-query -c xfwm4 -p /general/raise_on_click -n -t bool -s true
xfconf-query -c xsettings -p /Gtk/FontName -n -t string -s "${FONT_FAMILY} ${FONT_SIZE}"
echo "[OK] Applied Sonoma xfwm4 layout and Inter typography."
