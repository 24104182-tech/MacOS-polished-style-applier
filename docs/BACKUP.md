# Backup Strategy & Procedures

## 1. Backup Storage Location

All backups are stored separately from live configs in:

```
~/.local/share/kalios-sonoma/backups/
```

Archive permissions are restricted to owner-only (`0600`).

## 2. Running a Verified Full Backup

Use the tested helper script:

```bash
cd /home/vimal/.gemini/antigravity/scratch/KaliOS-Sonoma
./scripts/backup.sh
```

What `scripts/backup.sh` captures:
1. `~/.config/kalios-sonoma/` (`settings.json`, `picom.conf`)
2. `~/.config/picom/picom.conf`
3. `~/.config/autostart/kalios-sonoma.desktop`
4. `~/.config/gtk-3.0/settings.ini` and `~/.config/gtk-4.0/settings.ini`
5. `~/.config/touchegg/` and `~/.config/libinput-gestures.conf`
6. Live `xfconf` exports (`xfwm4`, `xsettings`, `xfce4-keyboard-shortcuts`, `xfce4-panel`, `xfce4-notifyd`)
7. Installed dependency manifest (`packages_manifest.txt`)

## 3. Integrity Verification

`scripts/backup.sh` automatically verifies both:
- `sha256sum -c kalios_backup_<TS>.tar.gz.sha256`
- `tar -tzf kalios_backup_<TS>.tar.gz`

To verify manually later:

```bash
cd ~/.local/share/kalios-sonoma/backups
sha256sum -c kalios_backup_20261225_192848.tar.gz.sha256
tar -tzf kalios_backup_20261225_192848.tar.gz
```

## 4. Automatic Snapshot Rotation

`core/theme_manager.py` automatically creates `pre_apply_<TS>.json` before appearance changes and rotates snapshots to retain:
- The **earliest original baseline** snapshot (never pruned)
- The **latest 8** snapshots

## 5. Key Existing Verified Backups

- `kalios_backup_20261225_192848.tar.gz` (+ `.sha256`) — Full Phase 5 verified archive (`8.1 KB`, restore-tested in `/tmp`)
- `phase4_20261225_192338/` — Pre-Phase-4 GTK `settings.ini` & keyboard shortcuts
- `phase1_20261225_185030/` — Pre-Phase-1 configs & `xfwm4`/`xsettings` dumps
- `panel1_clear_20261224_193049/` — Pre-retirement `xfce4-panel.xml` backup

See also: [RESTORE.md](RESTORE.md).
