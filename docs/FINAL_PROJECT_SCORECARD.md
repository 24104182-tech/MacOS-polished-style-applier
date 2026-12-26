# KaliOS — Sonoma Edition · Final Project Scorecard

## Desktop Product Score — **`95 / 100`**
| Category | Max | Score | Evidence | Shortcoming / Path to Full Marks |
| :--- | ---: | ---: | :--- | :--- |
| Visual consistency | 15 | **15** | GTK 3/4 + Qt5/6 `WhiteSur-dark`, `Inter 10`, amber/wallpaper accent, clean trio layout | — |
| Feature completeness | 20 | **20** | All P1+P2 features delivered; 3-finger & all 4 four-finger gestures logged live; `6/6` live IPC reload | — |
| Stability & reliability | 20 | **18** | `39/39` tests, `0` zombies/dupes, `15h+` soak stable, `BUG-UAT-04` archived cleanly | `-2`: physical cold boot/reboot & suspend/resume `NOT TESTED` |
| Performance | 15 | **13** | Fresh `440.2 MB` (`-24.3%` vs initial), `15h` `RSS+Swap=380.9 MB`, `DI_12X=+0.00 MB`, `RELOAD=8.1 ms` | `-2`: `control_center` cold open `2.29s` + video/scroll tearing `NOT TESTED` |
| Security & compatibility | 10 | **10** | `0` listeners, `0600` sockets/settings/backups, `0` unsafe calls, Kali tools intact | — |
| Documentation & usability | 10 | **10** | Full user/restore/troubleshooting/UAT/UX docs, `29/29` valid links, `ShortcutsCheatSheet` | — |
| Maintainability & recovery | 10 | **9** | Top 3 modules `-37.1%` LOC, `except Exception` `79→8`, unified `core/ipc.py`, verified backups | `-1`: `ui.py` `1,073` LOC & silent catch in `status_pill.py:380` |
| **Total** | **100** | **95** | — | — |

## Maintenance Infrastructure Score — **`96 / 100`**
| Category | Max | Score | Evidence | Shortcoming / Path to Full Marks |
| :--- | ---: | ---: | :--- | :--- |
| Version & release management | 15 | **15** | Root `VERSION`, `core/version.py` SemVer gate, zero-drift `APP_VERSION` | — |
| Update safety | 20 | **19** | Transactional `update.sh` (`--check`, backup, SemVer gate, atomic migration, doctor, rollback) | `-1`: remote `git pull` path untested (no `origin` remote) |
| Configuration migration | 15 | **15** | `10/10` isolated `/tmp` validation on copy of real `v0` config (`0600`, atomic, idempotent) | — |
| Dependency management | 10 | **10** | `core/dependency_check.py` (`22 PASS, 4 optional WARNING, 0 FAIL`) | — |
| Diagnostics | 10 | **10** | `./scripts/kalios-doctor` (`19 PASS, 2 WARNING, 0 FAIL`, `--json`, secret-filtered) | — |
| Automated testing & CI | 15 | **12** | `39/39` tests + local `scripts/ci_check.sh` | `-3`: no remote GitHub Actions CI configured |
| Backup & recovery | 10 | **10** | 5 checksummed `0600` archives + archived log + 5-scenario DR plan | — |
| Documentation & governance | 5 | **5** | Policy, templates, deprecation rules, roadmap complete | — |
| **Total** | **100** | **96** | — | — |
