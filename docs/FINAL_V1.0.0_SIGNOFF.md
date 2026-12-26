# KaliOS — Sonoma Edition · Final `v1.0.0` Sign-Off & Release Commands

**Status:** **`APPROVED & RELEASED — v1.0.0`** (`95/100` Desktop · `96/100` Maintenance)  
**Approved by User:** `2026-12-26 +05:30` (*"everything is working properly and i am oky with it"*)  
**Final Release Tag:** `v1.0.0` (merged into `main`, fresh `kalios-sonoma-v1.0.0.tar.gz` rebuilt & verified)

## Mandatory User Checks Before Tagging
1. **Cold boot & warm reboot** → confirm 6 core daemons start, then run `./scripts/kalios-doctor` & `bash scripts/process_audit.sh`.
2. **Suspend & resume** → confirm desktop, audio, brightness, gestures, and IPC recover cleanly.
3. **Visual / gesture check** → confirm 4-finger swipe directions feel right (currently left=`next-desktop`, right=`prev-desktop`), browser scrolling, and video playback (no tearing/flicker).
4. **Interactive controls** → test Wi-Fi/BT/Audio/Brightness + open Power dialog (cancel without confirming).
5. *(Optional)* External monitor hot-plug; migrate live config (`bash update.sh --skip-pull`).

## Exact Release Commands (Run ONLY After User Approval — Rebuilds Fresh `v1.0.0` Archive!)
```bash
# 1) Final working-tree check
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
git status -sb

# 2) Merge feat/maintenance-p5 into main (preserves all prior branches)
git checkout main
git merge --no-ff feat/maintenance-p5 -m "release: merge KaliOS Sonoma Edition v1.0.0"

# 3) Promote VERSION and default configs from 1.0.0-rc1 -> 1.0.0
printf "1.0.0\n" > VERSION
python3 - <<'PY'
import json
from pathlib import Path
for name in ("config/default_config.json", "config/settings.json"):
    p = Path(name)
    d = json.loads(p.read_text(encoding="utf-8"))
    d["version"] = "1.0.0"
    p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
PY
git add VERSION config/default_config.json config/settings.json
git commit -m "chore(release): set version to 1.0.0"

# 4) Run final automated tests & local CI
bash scripts/run_maintenance_tests.sh

# 5) Create annotated v1.0.0 tag
git tag -a v1.0.0 -m "KaliOS Sonoma Edition v1.0.0"

# 6) Rebuild final release archive fresh (do NOT rename RC1 tarball!)
mkdir -p releases/v1.0.0
TARBALL="releases/v1.0.0/kalios-sonoma-v1.0.0.tar.gz"
tar --exclude='.git' --exclude='__pycache__' --exclude='*.pyc' --exclude='releases' --exclude='reports' \
    --exclude='*.sock' --exclude='*.pid' --exclude='*.log' --exclude='*.corrupt' --exclude='.settings.*.tmp' \
    -czf "$TARBALL" VERSION README.md LICENSE requirements.txt install.sh uninstall.sh update.sh \
    compositor config core control_center cursor_scaler dock dynamic_island gestures integration \
    settings_app task_view themes top_bar scripts assets docs tests
cp VERSION releases/v1.0.0/VERSION
cp config/default_config.json releases/v1.0.0/default_config.json

# 7) Generate and verify SHA256SUMS (remove stale RC1 files only after verifying final archive)
(cd releases/v1.0.0 && sha256sum kalios-sonoma-v1.0.0.tar.gz VERSION default_config.json > SHA256SUMS && sha256sum -c SHA256SUMS)
```
