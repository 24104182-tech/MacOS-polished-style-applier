#!/usr/bin/env bash
# KaliOS Sonoma Edition — Verified Timestamped Full Configuration Backup
# Captures user configs, xfconf dumps, gesture configs, and package versions separately from originals.
set -euo pipefail

TS="$(date +%Y%m%d_%H%M%S)"
BACKUP_ROOT="${HOME}/.local/share/kalios-sonoma/backups"
STAGE="${BACKUP_ROOT}/snapshot_${TS}"
ARCHIVE="${BACKUP_ROOT}/kalios_backup_${TS}.tar.gz"
SHA_FILE="${ARCHIVE}.sha256"

mkdir -p "${STAGE}/configs" "${STAGE}/xfconf"

copy_if_exists() {
  local src="$1"
  local dst="$2"
  if [ -e "${src}" ]; then
    mkdir -p "$(dirname "${dst}")"
    cp -a "${src}" "${dst}"
  fi
}

# 1. User configuration files (excludes runtime sockets/pids/logs/caches)
copy_if_exists "${HOME}/.config/kalios-sonoma" "${STAGE}/configs/kalios-sonoma"
copy_if_exists "${HOME}/.config/picom" "${STAGE}/configs/picom"
copy_if_exists "${HOME}/.config/autostart/kalios-sonoma.desktop" "${STAGE}/configs/autostart/kalios-sonoma.desktop"
copy_if_exists "${HOME}/.config/gtk-3.0/settings.ini" "${STAGE}/configs/gtk-3.0/settings.ini"
copy_if_exists "${HOME}/.config/gtk-4.0/settings.ini" "${STAGE}/configs/gtk-4.0/settings.ini"
copy_if_exists "${HOME}/.config/touchegg" "${STAGE}/configs/touchegg"
copy_if_exists "${HOME}/.config/libinput-gestures.conf" "${STAGE}/configs/libinput-gestures.conf"

# 2. XFCE xfconf channel exports
if command -v xfconf-query >/dev/null 2>&1; then
  for ch in xfwm4 xsettings xfce4-keyboard-shortcuts xfce4-panel xfce4-notifyd; do
    xfconf-query -c "${ch}" -lv > "${STAGE}/xfconf/${ch}.txt" 2>/dev/null || true
  done
fi

# 3. Installed dependency version manifest
if command -v dpkg-query >/dev/null 2>&1; then
  dpkg-query -W -f='${Package}: ${Version}\n' \
    picom xfce4-panel xfwm4 xfce4-appfinder xfce4-notifyd xfce4-session \
    python3 python3-gi python3-cairo python3-evdev gir1.2-gtk-3.0 gir1.2-wnck-3.0 \
    brightnessctl network-manager bluez pipewire wireplumber libinput-tools xinput \
    x11-utils imagemagick 2>/dev/null | sort > "${STAGE}/packages_manifest.txt" || true
fi

# 4. Build archive + SHA-256 checksum & verify integrity
tar -czf "${ARCHIVE}" -C "${BACKUP_ROOT}" "snapshot_${TS}"
(cd "${BACKUP_ROOT}" && sha256sum "$(basename "${ARCHIVE}")" > "${SHA_FILE}")
(cd "${BACKUP_ROOT}" && sha256sum -c "$(basename "${SHA_FILE}")") >/dev/null
tar -tzf "${ARCHIVE}" >/dev/null
rm -rf "${STAGE}"

chmod 600 "${ARCHIVE}" "${SHA_FILE}"
echo "[OK] Verified backup archive: ${ARCHIVE}"
echo "[OK] Checksum file: ${SHA_FILE}"
ls -lh "${ARCHIVE}"
