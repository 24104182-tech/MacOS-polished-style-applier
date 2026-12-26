# KaliOS — Sonoma Edition · Versioning Policy

## Semantic Versioning (`MAJOR.MINOR.PATCH[-prerelease]`)
- **MAJOR:** Incompatible architecture or configuration schema changes (blocked from automatic upgrade; requires explicit manual migration).
- **MINOR:** Backward-compatible new features or components.
- **PATCH:** Bug fixes, maintenance, security hardening, and performance improvements.
- **Pre-release suffix:** `-rc1`, `-alpha`, `-beta`, or `-dev` for unapproved builds.

## Single Source of Truth
- Root file: `VERSION` (currently `1.0.0-rc1`, matching `releases/v1.0.0/VERSION` and `config/default_config.json`).
- Runtime constant: `core.APP_VERSION` (read dynamically from `VERSION`; zero hardcoded drift).
- CLI reporter:
  ```bash
  python3 -m core.version
  python3 -m core.version --json
  ./scripts/kalios-doctor --version
  ```
- Git tag convention: annotated tags `vMAJOR.MINOR.PATCH` on `main` only after manual sign-off (`v1.0.0` is **not** yet created).
- Upgrade compatibility gate: `core.version.is_upgrade_compatible(current, target)` blocks downgrades and major version jumps automatically.
