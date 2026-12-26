# KaliOS — Sonoma Edition · Disaster Recovery Plan

## Backup Storage & Retention
- Location: `~/.local/share/kalios-sonoma/backups/` (archives mode `0600` + matching `.sha256`).
- Retention policy: **never auto-delete older backups**; prune only manually after verifying newer archives pass `sha256sum -c`.
- Secret hygiene: `scripts/backup.sh` collects only KaliOS/XFCE/GTK/Picom/gesture configs and `packages_manifest.txt` — no passwords, SSH keys, browser cookies, or tokens.

## Five Recovery Procedures

### 1. Configuration Backup (Non-Destructive)
```bash
bash scripts/backup.sh
(cd ~/.local/share/kalios-sonoma/backups && sha256sum -c "$(ls -t kalios_backup_*.tar.gz.sha256 | head -n1)")
```

### 2. Project Backup (Git + Release Archive)
```bash
git status -sb
git log --oneline -n 5
# Releases live cleanly in releases/v1.0.0/ with SHA256SUMS.
```

### 3. Update Rollback
```bash
git checkout <previous-commit-or-branch>
bash scripts/restart.sh
./scripts/kalios-doctor
# Or restore pre-migration settings:
cp -a ~/.config/kalios-sonoma/settings.json.pre_migrate_*.bak ~/.config/kalios-sonoma/settings.json
```

### 4. Recovery After Failed Startup
```bash
bash scripts/stop.sh
tail -n 30 "$XDG_RUNTIME_DIR/kalios-sonoma/"*.log
bash scripts/start.sh
./scripts/kalios-doctor
# If Picom fails, XFWM4 compositing is restored automatically.
```

### 5. Complete KaliOS Removal
```bash
bash scripts/stop.sh
bash uninstall.sh
# Original Kali Linux packages & tools remain untouched.
```

## Isolated Restoration Verification
Backup `kalios_backup_20261226_104917.tar.gz` (`8.1K`, `0600`) was created and checksum-verified; sandbox `/tmp` extract + byte-diff restoration was verified in Phase 4 (`kalios_backup_20261225_200650.tar.gz`).
