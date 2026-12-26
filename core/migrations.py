"""Versioned configuration schema migration system with automatic backups."""

from __future__ import annotations

import copy
import json
import logging
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("kalios.migrations")

CURRENT_SCHEMA_VERSION = 1

MigrationFn = Callable[[Dict[str, Any]], Tuple[Dict[str, Any], List[str]]]


def _migrate_v0_to_v1(data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Upgrade legacy unversioned config dicts to schema v1 without overwriting user prefs."""
    out = copy.deepcopy(data)
    notes: List[str] = []

    dock = out.setdefault("dock", {})
    if isinstance(dock, dict) and "use_liquid_dock" not in dock:
        dock["use_liquid_dock"] = True
        notes.append("Added dock.use_liquid_dock=True")

    cc = out.setdefault("control_center", {})
    if isinstance(cc, dict) and "accent_mode" not in cc:
        cc["accent_mode"] = "amber"
        notes.append("Added control_center.accent_mode='amber'")

    sys_sec = out.setdefault("system", {})
    if isinstance(sys_sec, dict) and "overlay_idle_exit_s" not in sys_sec:
        sys_sec["overlay_idle_exit_s"] = 180
        notes.append("Added system.overlay_idle_exit_s=180")
    if isinstance(sys_sec, dict) and "log_level" not in sys_sec:
        sys_sec["log_level"] = "INFO"
        notes.append("Added system.log_level='INFO'")

    # Legacy alias normalization (preserve original values when present).
    di = out.setdefault("dynamic_island", {})
    if isinstance(di, dict) and "top_offset" in di and "top_margin" not in di:
        di["top_margin"] = di.pop("top_offset")
        notes.append("Renamed legacy dynamic_island.top_offset -> top_margin")

    out["schema_version"] = 1
    notes.append("Set schema_version=1")
    return out, notes


MIGRATIONS: Dict[int, MigrationFn] = {
    0: _migrate_v0_to_v1,
}


def detect_schema_version(data: Dict[str, Any]) -> int:
    raw = data.get("schema_version", 0)
    if isinstance(raw, bool):
        return 0
    if isinstance(raw, int) and raw >= 0:
        return raw
    return 0


def migrate_config_dict(
    data: Dict[str, Any],
    target_version: int = CURRENT_SCHEMA_VERSION,
) -> Tuple[Dict[str, Any], List[str]]:
    """Run all sequential migrations in memory and return (migrated_dict, notes)."""
    if not isinstance(data, dict):
        raise ValueError("Configuration root must be a JSON object")
    cur_ver = detect_schema_version(data)
    if cur_ver > target_version:
        raise ValueError(
            f"Config schema_version {cur_ver} is newer than supported version {target_version}"
        )
    working = copy.deepcopy(data)
    all_notes: List[str] = []
    while cur_ver < target_version:
        fn = MIGRATIONS.get(cur_ver)
        if fn is None:
            raise ValueError(f"No migration path registered from schema v{cur_ver}")
        working, step_notes = fn(working)
        all_notes.extend([f"[v{cur_ver}->v{cur_ver + 1}] {n}" for n in step_notes])
        cur_ver += 1
    return working, all_notes


def backup_config_file(path: Path, backup_dir: Optional[Path] = None) -> Path:
    """Create a mode-0600 timestamped backup copy of a configuration file."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_dir = Path(backup_dir) if backup_dir else path.parent
    dest_dir.mkdir(parents=True, exist_ok=True)
    backup_path = dest_dir / f"{path.name}.pre_migrate_{ts}.bak"
    shutil.copy2(path, backup_path)
    os.chmod(backup_path, 0o600)
    return backup_path


def migrate_config_file(
    path: Path,
    target_version: int = CURRENT_SCHEMA_VERSION,
    backup_dir: Optional[Path] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Migrate a JSON config file atomically with automatic pre-migration backup."""
    path = Path(path)
    if not path.is_file():
        return {"ok": False, "error": f"config not found: {path}"}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": f"failed parsing {path}: {exc}"}
    if not isinstance(raw, dict):
        return {"ok": False, "error": f"config root is not a JSON object: {path}"}

    from_ver = detect_schema_version(raw)
    if from_ver == target_version:
        return {"ok": True, "migrated": False, "from_version": from_ver, "to_version": target_version, "notes": []}

    try:
        migrated, notes = migrate_config_dict(raw, target_version=target_version)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    if dry_run:
        return {
            "ok": True,
            "migrated": False,
            "dry_run": True,
            "from_version": from_ver,
            "to_version": target_version,
            "notes": notes,
        }

    bak = backup_config_file(path, backup_dir=backup_dir)
    payload = json.dumps(migrated, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".migrate.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, str(path))
    except OSError as exc:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        return {"ok": False, "error": f"atomic write failed: {exc}", "backup": str(bak)}

    for note in notes:
        logger.info("Migration %s: %s", path.name, note)
    return {
        "ok": True,
        "migrated": True,
        "from_version": from_ver,
        "to_version": target_version,
        "backup": str(bak),
        "notes": notes,
    }
