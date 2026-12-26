"""KaliOS Sonoma Edition core infrastructure package."""

import os
import tempfile
from pathlib import Path

from core.version import read_version

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "KaliOS Sonoma Edition"
APP_VERSION = read_version()
CONFIG_DIR = Path.home() / ".config" / "kalios-sonoma"
DATA_DIR = Path.home() / ".local" / "share" / "kalios-sonoma"
CACHE_DIR = Path.home() / ".cache" / "kalios-sonoma"


def _resolve_runtime_dir() -> Path:
    env_xdg = os.environ.get("XDG_RUNTIME_DIR")
    if env_xdg and Path(env_xdg).is_dir() and os.access(env_xdg, os.W_OK):
        return Path(env_xdg) / "kalios-sonoma"
    preferred = CACHE_DIR / "run"
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        if os.access(preferred, os.W_OK):
            return preferred
    except OSError:
        pass
    return Path(tempfile.gettempdir()) / f"kalios-sonoma-{os.getuid()}"


RUNTIME_DIR = _resolve_runtime_dir()
BACKUP_DIR = Path.home() / ".local" / "share" / "kalios-sonoma" / "backups"
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "default_config.json"
PROJECT_SETTINGS_PATH = PROJECT_ROOT / "config" / "settings.json"
USER_SETTINGS_PATH = CONFIG_DIR / "settings.json"
IPC_SOCKET_PATH = RUNTIME_DIR / "dynamic_island.sock"
TASK_VIEW_SOCKET_PATH = RUNTIME_DIR / "task_view.sock"
CONTROL_CENTER_SOCKET_PATH = RUNTIME_DIR / "control_center.sock"
GESTURE_SOCKET_PATH = RUNTIME_DIR / "gestures.sock"
