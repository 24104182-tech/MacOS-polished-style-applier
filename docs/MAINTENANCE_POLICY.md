# KaliOS — Sonoma Edition · Maintenance Policy & Governance

## Issue Categories
1. **Critical** — data loss, security vulnerability, unusable desktop (P0)
2. **Stability** — crashes, zombies, duplicate daemons, failed startup (P1)
3. **Performance** — measurable RSS leak, CPU spike, severe lag (P2)
4. **Compatibility** — Kali/XFCE/Picom/GTK/Qt/touchpad upgrade breakage (P2)
5. **Security** — socket/config permissions, unsafe command execution, leaked logs (P0/P1)
6. **Feature Request** — backward-compatible enhancements (P3)
7. **Documentation** — guides, links, accuracy fixes (P3)

## Bug Report Template
- **Title / Category / Severity:**
- **KaliOS Version:** output of `python3 -m core.version`
- **Doctor Output:** output of `./scripts/kalios-doctor --json` *(strip any personal paths if desired)*
- **Steps to Reproduce / Expected / Actual:**
- **Recent Log Snippet:** last 15 lines from `/run/user/1000/kalios-sonoma/<component>.log`

## Feature Request Template
- **Problem & Purpose:**
- **Resource Impact:** RAM / CPU / daemon count (target `+0` permanent daemons)
- **Compatibility Impact:** X11, XFCE 4.20, Picom v13, Intel i3 / `7.5 GiB` RAM
- **Test & Rollback Plan:**

## Release & Regression Checklist
- [ ] Clean Git tree on target branch
- [ ] `VERSION`, `config/default_config.json`, `config/settings.json` synchronized
- [ ] `bash scripts/run_maintenance_tests.sh` passes (`0` failures, `0` warnings)
- [ ] `bash scripts/backup.sh` verified
- [ ] `./scripts/kalios-doctor` reports `0 FAIL`
- [ ] Manual physical checks completed for hardware-touching changes
- [ ] Changelog and `KNOWN_ISSUES.md` updated

## Deprecation Policy
Deprecated settings remain accepted via `core/migrations.py` for at least one MINOR version with a logged warning before removal in a MAJOR release.
