# KaliOS — Sonoma Edition Documentation

Welcome to the technical documentation for **KaliOS Sonoma Edition**, a macOS Sonoma / Liquid Glass-inspired desktop suite built natively on **Kali Linux Rolling (XFCE 4.20, X11, Picom v13, Python 3.14 / GTK 3.24)**.

## Documentation Index

| Document | Purpose |
| :--- | :--- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System layers, module responsibilities, IPC topology, and runtime design |
| [INSTALLATION.md](INSTALLATION.md) | Verified package versions, dependencies, setup steps, and post-install checks |
| [CONFIGURATION.md](CONFIGURATION.md) | Authoritative config hierarchy, keys, shortcuts, gestures, themes, and env vars |
| [BACKUP.md](BACKUP.md) | Timestamped backup strategy, archive format, checksum verification, and rotation |
| [RESTORE.md](RESTORE.md) | Safe component recovery procedures and full desktop rollback |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Symptoms, causes, diagnostics, and fixes for common issues |
| [DEVELOPMENT.md](DEVELOPMENT.md) | Folder structure, conventions, safe modification workflow, and testing |
| [CHANGELOG.md](CHANGELOG.md) | Chronological development and closure history |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | Verified limitations, unexecuted manual tests, and deferred debt |

## Quick Lifecycle Commands

```bash
./scripts/start.sh                                       # Start KaliOS stack
./scripts/stop.sh                                        # Stop KaliOS daemons
./scripts/restart.sh                                     # Restart KaliOS stack
./scripts/backup.sh                                      # Create verified timestamped backup
./scripts/restore_backup.sh                              # Emergency rollback
./scripts/process_audit.sh                               # Verify 0 duplicate daemons
./scripts/compositor_check.sh                            # Verify Picom & XFWM4 state
./scripts/gesture_check.sh                               # Verify touchpad & evdev daemon
python3 -m unittest discover -s tests -v                 # Run 22 automated tests
```
