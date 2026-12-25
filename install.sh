#!/usr/bin/env bash
# =====================================================================
# KaliOS Sonoma Edition — Safe Interactive Installer
# - User-level changes preferred; sudo used ONLY for apt packages.
# - Backs up existing configs before modifying anything.
# - Never blindly executes remote shell scripts.
# =====================================================================
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

if [ "$(id -u)" -eq 0 ]; then
  echo "[ERROR] Do NOT run install.sh as root. Run as your regular desktop user." >&2
  exit 1
fi

echo "=========================================="
echo "   KaliOS Sonoma Edition — Installer"
echo "=========================================="

# 1. Detect OS & Desktop
echo "[1/9] Detecting system environment..."
python3 -m core.system_detector

# 2. Check free disk space (require >= 300 MB)
FREE_MB="$(df -Pm "${HOME}" | awk 'NR==2 {print $4}')"
if [ "${FREE_MB}" -lt 300 ]; then
  echo "[ERROR] Insufficient free disk space (${FREE_MB} MB available, need >= 300 MB)." >&2
  exit 1
fi
echo "[OK] Free disk space: ${FREE_MB} MB"

# 3. Ask permission before making changes
echo ""
echo "This installer will:"
echo "  - Back up your current XFCE theme, Picom, and Plank settings"
echo "  - Optionally install missing packages via sudo apt (plank, fonts-inter, picom, etc.)"
echo "  - Optionally clone WhiteSur GTK & Icon themes into ~/.local/share/kalios-sonoma/src for inspection"
echo "  - Generate user config in ~/.config/kalios-sonoma/"
echo "  - Generate a Sonoma-inspired dark aurora wallpaper"
echo "  - Install a user-level autostart entry in ~/.config/autostart/"
echo ""
read -r -p "Proceed with installation? [y/N]: " CONFIRM
if [[ ! "${CONFIRM}" =~ ^[Yy]$ ]]; then
  echo "Aborted. No changes were made."
  exit 0
fi

# 4. Back up existing configurations
echo "[2/9] Creating backups..."
python3 - <<'PY'
from core.theme_manager import backup_xfce_appearance
from compositor.compatibility import backup_existing_picom_config
from dock.plank_manager import backup_plank_config

b1 = backup_xfce_appearance("install_backup")
b2 = backup_existing_picom_config()
b3 = backup_plank_config()
print(f"  XFCE backup:  {b1 or 'skipped (no DISPLAY)'}")
print(f"  Picom backup: {b2 or 'none existed'}")
print(f"  Plank backup: {b3 or 'none existed'}")
PY

# 5. Check dependencies & optionally install missing ones
echo "[3/9] Checking dependencies..."
MISSING_PKGS=()
command -v picom >/dev/null 2>&1 || MISSING_PKGS+=(picom)
command -v plank >/dev/null 2>&1 || MISSING_PKGS+=(plank)
command -v xdotool >/dev/null 2>&1 || MISSING_PKGS+=(xdotool)
command -v xrandr >/dev/null 2>&1 || MISSING_PKGS+=(x11-xserver-utils)
command -v sensors >/dev/null 2>&1 || MISSING_PKGS+=(lm-sensors)
fc-match "Inter" 2>/dev/null | grep -qi inter || MISSING_PKGS+=(fonts-inter)
python3 -c "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk" >/dev/null 2>&1 || MISSING_PKGS+=(python3-gi gir1.2-gtk-3.0)
python3 -c "import cairo" >/dev/null 2>&1 || MISSING_PKGS+=(python3-cairo)
python3 -c "import psutil" >/dev/null 2>&1 || MISSING_PKGS+=(python3-psutil)
python3 -c "import dbus" >/dev/null 2>&1 || MISSING_PKGS+=(python3-dbus)
python3 -c "import PIL" >/dev/null 2>&1 || MISSING_PKGS+=(python3-pil)

if [ "${#MISSING_PKGS[@]}" -gt 0 ]; then
  echo "Missing optional/required packages: ${MISSING_PKGS[*]}"
  read -r -p "Install missing packages using sudo apt? [y/N]: " INSTALL_PKGS
  if [[ "${INSTALL_PKGS}" =~ ^[Yy]$ ]]; then
    sudo apt-get update
    sudo apt-get install -y "${MISSING_PKGS[@]}"
  else
    echo "[WARN] Skipping package install. KaliOS will use safe fallbacks where needed."
  fi
else
  echo "[OK] All core packages already installed."
fi

# 6. Optional WhiteSur themes (clone & inspect — NEVER blindly pipe curl | bash)
echo "[4/9] Optional macOS WhiteSur themes..."
if [ ! -d "${HOME}/.local/share/themes/WhiteSur-Dark" ] && [ ! -d "/usr/share/themes/WhiteSur-Dark" ]; then
  read -r -p "Clone WhiteSur GTK & Icon themes for inspection & installation? [y/N]: " GET_WS
  if [[ "${GET_WS}" =~ ^[Yy]$ ]]; then
    SRC_DIR="${HOME}/.local/share/kalios-sonoma/src"
    mkdir -p "${SRC_DIR}"
    if [ ! -d "${SRC_DIR}/WhiteSur-gtk-theme" ]; then
      git clone --depth=1 https://github.com/vinceliuice/WhiteSur-gtk-theme.git "${SRC_DIR}/WhiteSur-gtk-theme"
    fi
    if [ ! -d "${SRC_DIR}/WhiteSur-icon-theme" ]; then
      git clone --depth=1 https://github.com/vinceliuice/WhiteSur-icon-theme.git "${SRC_DIR}/WhiteSur-icon-theme"
    fi
    echo "Cloned into ${SRC_DIR}. You may inspect install.sh before running."
    read -r -p "Run inspected WhiteSur GTK & Icon dark installers now (user-level)? [y/N]: " RUN_WS
    if [[ "${RUN_WS}" =~ ^[Yy]$ ]]; then
      (cd "${SRC_DIR}/WhiteSur-gtk-theme" && ./install.sh -c Dark -d "${HOME}/.local/share/themes")
      (cd "${SRC_DIR}/WhiteSur-icon-theme" && ./install.sh -d "${HOME}/.local/share/icons")
    fi
  fi
else
  echo "[OK] WhiteSur-Dark theme already present."
fi

# 7. Make scripts executable & write user config + wallpaper + autostart
echo "[5/9] Setting permissions and generating user config & wallpaper..."
chmod +x "${PROJECT_ROOT}/scripts/"*.sh "${PROJECT_ROOT}/themes/xfce/xfwm4_sonoma.sh" "${PROJECT_ROOT}/install.sh" "${PROJECT_ROOT}/uninstall.sh" "${PROJECT_ROOT}/update.sh"

python3 - <<'PY'
from core.config_manager import ConfigManager
from core.theme_manager import ensure_default_wallpaper, apply_appearance
from core.autostart_manager import enable_autostart
from compositor.compatibility import detect_picom_capabilities, generate_picom_config, backup_existing_picom_config, USER_PICOM_CONF
from core.system_detector import detect_system
from dock.plank_manager import apply_plank_settings

cfg = ConfigManager()
wp = ensure_default_wallpaper()
if wp and not cfg.get("appearance", "wallpaper_path", ""):
    cfg.set("appearance", "wallpaper_path", str(wp))
cfg.save()

rep = detect_system()
caps = detect_picom_capabilities(is_vm_or_sw=rep.is_vm_or_sw_gpu)
gen_conf = generate_picom_config(cfg.data, caps)
print(f"[6/9] Generated Picom config: {gen_conf}")

print("[7/9] Applying theme & Plank dock configuration...")
app_res = apply_appearance(cfg.data, create_backup=False)
for m in app_res["messages"]:
    print("  ", m)
ok_p, msg_p = apply_plank_settings(cfg.data)
print("  ", msg_p)

if cfg.get("system", "autostart", True):
    desk = enable_autostart()
    print(f"[8/9] Enabled user autostart: {desk}")
PY

# 8. Start KaliOS if inside an active X11 session
echo "[9/9] Starting KaliOS Sonoma Edition..."
if [ -n "${DISPLAY:-}" ]; then
  bash "${PROJECT_ROOT}/scripts/start.sh"
  sleep 1.2
  bash "${PROJECT_ROOT}/scripts/diagnostics.sh" | tail -n 10
else
  echo "[INFO] No active DISPLAY detected. Log into XFCE or run: ${PROJECT_ROOT}/scripts/start.sh"
fi

echo ""
echo "=========================================="
echo " Installation complete!"
echo " Launch Settings: python3 -m settings_app.main"
echo " Diagnostics:     ${PROJECT_ROOT}/scripts/diagnostics.sh"
echo " Emergency undo:  ${PROJECT_ROOT}/scripts/restore_backup.sh"
echo "=========================================="
