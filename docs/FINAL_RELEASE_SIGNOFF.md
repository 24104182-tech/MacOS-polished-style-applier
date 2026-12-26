# KaliOS — Sonoma Edition · Final Release Sign-Off (`v1.0.0-rc1`)

**Date:** 2026-12-25 +05:30  
**Release Candidate Branch:** `release/v1.0.0-rc1` (branched from `feat/post-release-p2` at `f3b8fcc`)  
**Release Package:** `releases/v1.0.0/kalios-sonoma-v1.0.0-rc1.tar.gz` (`SHA256SUMS OK`)  
**Git Tag `v1.0.0`:** **NOT CREATED** (awaiting user physical sign-off & approval)

---

## Final Release Gates
| Gate | Requirement | Status |
| :--- | :--- | :---: |
| **Gate A — Code Integrity** | Clean tree, linear branches preserved, `32/32` tests passing | **PASS** |
| **Gate B — Functional Quality** | `0` P0, `0` P1, `0` P2 defects; manual items honestly marked `NOT TESTED` | **PASS** *(software)* |
| **Gate C — Reliability** | `0` zombies, `0` duplicates, recovery/stale-socket/corrupt-JSON verified | **PASS** |
| **Gate D — Performance** | Core 6 `440.2 MB` / Python 5 `320.2 MB`, `DI_12X_TAB_DELTA=+0.00 MB`, `RELOAD_ALL_6=8.1ms`, `+0` daemons | **PASS** |
| **Gate E — Security & Recovery** | `0` listeners, `0600` sockets/settings, `0` secrets, verified backup & `/tmp` restore | **PASS** |
| **Gate F — Docs & Packaging** | `releases/v1.0.0/` built, `CLEAN_NO_FORBIDDEN_FILES`, `SHA256SUMS OK`, `32/32` sandbox tests | **PASS** |

## Final User Acceptance Score (`95 / 100`)
| Category | Max | P3 Audit | P4 UAT | Evidence |
| :--- | ---: | ---: | ---: | :--- |
| Visual consistency | 15 | 15 | **15** | GTK 3/4 + Qt5/6 `WhiteSur-dark`, accent toggle, `Inter 10`, clean trio layout |
| Feature completeness | 20 | 20 | **20** | All P1+P2 features delivered; 3-finger & 4-finger Up observed live; `6/6` live IPC reload (`8.1ms`) |
| Stability & reliability | 20 | 18 | **18** | `32/32` tests, `0` zombies/dupes, real `180s` reap + relaunch observed (`-2`: cold boot/reboot/suspend `NOT TESTED`) |
| Performance | 15 | 13 | **13** | Core 6 `440.2 MB` (`-24.3%` vs initial `581.3 MB`), `0.00 MB` DI leak (`-2`: Control Center cold open `2.29s` + tearing `NOT TESTED`) |
| Security & compatibility | 10 | 10 | **10** | `0` listeners, `0600` sockets/settings, `0` unsafe calls, Kali tools intact |
| Documentation & usability | 10 | 10 | **10** | Complete user guide, release notes, recovery/UAT/UX docs |
| Maintainability & recovery | 10 | 9 | **9** | Top 3 files `-37.1%` LOC, `except Exception` `79→8`, unified `core/ipc.py`, verified backups (`-1`: `ui.py` `1,073` LOC) |
| **Total** | **100** | **95** | **95** | **Decision: `CONDITIONALLY READY FOR v1.0.0`** |

## Release Decision
**`CONDITIONALLY READY FOR v1.0.0`**

No critical, high, or medium software blockers remain. The final `v1.0.0` Git tag is **intentionally held** until you complete the physical checklist below:
1. Cold boot / warm reboot → confirm all 6 core daemons autostart (`bash scripts/process_audit.sh`).
2. Suspend & resume → confirm desktop responsiveness.
3. Physical 4-finger swipe **Down** (App Exposé) and **Left/Right** (workspaces).
4. Scroll a long webpage & play video → confirm no tearing/flicker.
5. *(Optional)* External monitor hot-plug, Wi-Fi/BT toggle, Power confirmation dialog.

## Exact User-Approved Merge & Tag Commands (Run ONLY After Physical Sign-Off)
```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
git checkout main
git merge --no-ff release/v1.0.0-rc1 -m "release: merge KaliOS Sonoma Edition v1.0.0"
git tag -a v1.0.0 -m "KaliOS Sonoma Edition v1.0.0"
git log --oneline --decorate -n 5
```
