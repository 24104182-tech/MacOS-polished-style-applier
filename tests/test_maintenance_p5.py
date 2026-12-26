"""Maintenance infrastructure tests (versioning, migrations, dependency check, doctor, updater)."""

from __future__ import annotations

import json
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from core import APP_VERSION, PROJECT_ROOT
from core.dependency_check import check_dependencies
from core.migrations import (
    CURRENT_SCHEMA_VERSION,
    detect_schema_version,
    migrate_config_dict,
    migrate_config_file,
)
from core.version import is_upgrade_compatible, parse_semver, read_version


class TestMaintenancePhase5(unittest.TestCase):
    def test_central_version_matches_app_version_and_release(self) -> None:
        root_ver = read_version()
        self.assertEqual(APP_VERSION, root_ver)
        rel_ver = (PROJECT_ROOT / "releases" / "v1.0.0" / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(root_ver, rel_ver)
        parsed = parse_semver(root_ver)
        self.assertIsNotNone(parsed)
        self.assertEqual((parsed.major, parsed.minor, parsed.patch), (1, 0, 0))

    def test_upgrade_compatibility_rules(self) -> None:
        ok, _ = is_upgrade_compatible("1.0.0-rc1", "1.0.0")
        self.assertTrue(ok)
        ok, _ = is_upgrade_compatible("1.0.0", "1.1.0")
        self.assertTrue(ok)
        ok, msg = is_upgrade_compatible("1.2.0", "1.1.0")
        self.assertFalse(ok)
        self.assertIn("downgrade", msg)
        ok, msg = is_upgrade_compatible("1.0.0", "2.0.0")
        self.assertFalse(ok)
        self.assertIn("manual migration", msg)

    def test_config_migration_v0_to_v1_preserves_user_prefs(self) -> None:
        legacy = {
            "appearance": {"accent_color": "#112233"},
            "dynamic_island": {"top_offset": 14, "width": 450},
            "dock": {"icon_size": 52},
        }
        self.assertEqual(detect_schema_version(legacy), 0)
        migrated, notes = migrate_config_dict(legacy, target_version=CURRENT_SCHEMA_VERSION)
        self.assertEqual(migrated["schema_version"], 1)
        self.assertEqual(migrated["appearance"]["accent_color"], "#112233")
        self.assertEqual(migrated["dynamic_island"]["top_margin"], 14)
        self.assertNotIn("top_offset", migrated["dynamic_island"])
        self.assertEqual(migrated["dock"]["icon_size"], 52)
        self.assertTrue(migrated["dock"]["use_liquid_dock"])
        self.assertEqual(migrated["control_center"]["accent_mode"], "amber")
        self.assertGreater(len(notes), 0)

    def test_config_migration_file_backup_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "settings.json"
            original = json.dumps({"appearance": {"mode": "dark"}, "dock": {"icon_size": 46}})
            cfg_path.write_text(original, encoding="utf-8")

            dry = migrate_config_file(cfg_path, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertFalse(dry["migrated"])
            self.assertEqual(cfg_path.read_text(encoding="utf-8"), original)

            real = migrate_config_file(cfg_path, dry_run=False)
            self.assertTrue(real["ok"])
            self.assertTrue(real["migrated"])
            bak = Path(real["backup"])
            self.assertTrue(bak.is_file())
            self.assertEqual(stat.S_IMODE(bak.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(cfg_path.stat().st_mode), 0o600)

            updated = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(updated["schema_version"], CURRENT_SCHEMA_VERSION)
            self.assertEqual(updated["dock"]["icon_size"], 46)

            # Re-running is a safe no-op.
            noop = migrate_config_file(cfg_path, dry_run=False)
            self.assertTrue(noop["ok"])
            self.assertFalse(noop["migrated"])

    def test_config_migration_rejects_future_schema_and_corrupt_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            future = Path(tmp) / "future.json"
            future.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")
            res = migrate_config_file(future)
            self.assertFalse(res["ok"])

            corrupt = Path(tmp) / "corrupt.json"
            corrupt.write_text("{not-json", encoding="utf-8")
            res2 = migrate_config_file(corrupt)
            self.assertFalse(res2["ok"])

    def test_dependency_checker_no_required_failures(self) -> None:
        items = check_dependencies()
        self.assertGreater(len(items), 10)
        fails = [i.name for i in items if i.status == "FAIL"]
        self.assertEqual(fails, [], f"Missing required deps: {fails}")

    def test_kalios_doctor_and_updater_check_cli(self) -> None:
        doctor = PROJECT_ROOT / "scripts" / "kalios-doctor"
        ver_res = subprocess.run([str(doctor), "--version"], stdout=subprocess.PIPE, text=True, timeout=5, check=False)
        self.assertEqual(ver_res.returncode, 0)
        self.assertIn(APP_VERSION, ver_res.stdout)

        upd_res = subprocess.run(
            ["bash", str(PROJECT_ROOT / "update.sh"), "--check", "--skip-pull"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(upd_res.returncode, 0, upd_res.stderr)
        self.assertIn("Dry-run complete", upd_res.stdout)

        mod_res = subprocess.run(
            [sys.executable, "-W", "error", "-m", "core.version"],
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=5,
            check=False,
        )
        self.assertEqual(mod_res.returncode, 0, mod_res.stderr)
        self.assertIn(APP_VERSION, mod_res.stdout)


if __name__ == "__main__":
    unittest.main()
