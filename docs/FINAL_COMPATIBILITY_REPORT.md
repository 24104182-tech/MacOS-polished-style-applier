# KaliOS — Sonoma Edition · Final Compatibility & Security Report

## Application & Kali Security Tool Compatibility
- **Browsers:** `firefox-esr`, `google-chrome`, `chromium` — **INSTALLED** (unmodified).
- **Desktop essentials:** `qterminal`, `thunar`, `mousepad`, `xfce4-appfinder`, `pavucontrol`, `blueman-manager`, `nm-connection-editor` — **INSTALLED**.
- **Media players:** `vlc`, `mpv`, `spotify` — **NOT INSTALLED** (`NOT TESTED`; MPRIS2 gradient fallback verified).
- **Kali Linux security tools:** `nmap`, `tcpdump`, `wireshark`, `hydra`, `sqlmap`, `msfconsole` — **ALL PRESENT & UNTOUCHED**.

## Security & System Integrity Verification
- **Network listeners (`ss -tulpn`):** `0` KaliOS TCP/UDP listeners (only Python UDP listener `PID 2808` is stock `/usr/bin/wsdd --no-h`).
- **IPC socket permissions:** All active Unix sockets in `/run/user/1000/kalios-sonoma/` verified **`srw-------` (`0600`)**.
- **Settings file permissions:** `~/.config/kalios-sonoma/settings.json` verified **`-rw-------` (`0600`)**.
- **Privileged commands:** `NO_SUDO_IN_RUNTIME_SCRIPTS` (`start.sh`, `stop.sh`, `restart.sh`, `backup.sh` run entirely unprivileged).
- **Unsafe command construction:** `0` runtime uses of `shell=True`, `os.system()`, `eval()`, or `exec()` (2 docstring mentions only).
- **Log hygiene:** `NO_SECRETS_IN_LOGS` across all `/run/user/1000/kalios-sonoma/*.log` files.
- **Autostart entries (`~/.config/autostart/`):** `kalios-sonoma.desktop` + stock Kali `fix-old-genmon-config.desktop`.
- **Backup & rollback:** `kalios_backup_20261225_200650.tar.gz` (`8.1K`, `0600`, `sha256sum -c OK`, sandbox byte-diff **MATCH**).
