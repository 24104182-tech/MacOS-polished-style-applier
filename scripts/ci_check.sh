#!/usr/bin/env bash
# KaliOS Sonoma Edition — Local Reproducible CI Pipeline (no remote credentials required)
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${PROJECT_ROOT}"
export PYTHONPATH="${PROJECT_ROOT}:${PYTHONPATH:-}"

echo "=== [1/6] Version Consistency ==="
python3 -m core.version

echo "=== [2/6] Python Syntax Compilation ==="
python3 -m compileall -q core dynamic_island control_center dock gestures task_view settings_app cursor_scaler compositor integration top_bar tests

echo "=== [3/6] Unit & Maintenance Test Suite ==="
python3 -W default -m unittest discover -s tests -q

echo "=== [4/6] Config Schema Validation ==="
python3 - <<'PY'
import json
from pathlib import Path
from core.config_manager import validate_config
from core.migrations import CURRENT_SCHEMA_VERSION, detect_schema_version

defaults = json.loads(Path("config/default_config.json").read_text(encoding="utf-8"))
repo_cfg = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
assert detect_schema_version(defaults) == CURRENT_SCHEMA_VERSION
assert detect_schema_version(repo_cfg) == CURRENT_SCHEMA_VERSION
_, warns = validate_config(repo_cfg, defaults)
assert not warns, f"Unexpected config warnings: {warns}"
print(f"[OK] Config schema v{CURRENT_SCHEMA_VERSION} valid (0 warnings)")
PY

echo "=== [5/6] Dependency Check ==="
python3 -m core.dependency_check >/dev/null
echo "[OK] Required dependencies present"

echo "=== [6/6] Documentation Local Link Check ==="
python3 - <<'PY'
import re
from pathlib import Path

broken = []
link_re = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")
checked = 0
for md in sorted(Path("docs").glob("*.md")):
    for target in link_re.findall(md.read_text(encoding="utf-8")):
        if target.startswith(("http://", "https://", "mailto:", "file://")):
            continue
        checked += 1
        if not (md.parent / target).exists():
            broken.append(f"{md}: -> {target}")
if broken:
    raise SystemExit("Broken doc links:\n" + "\n".join(broken))
print(f"[OK] {checked} local markdown links verified (0 broken)")
PY

echo "=== Local CI PASSED ==="
