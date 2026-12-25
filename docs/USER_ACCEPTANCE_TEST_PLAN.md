# KaliOS — Sonoma Edition · User Acceptance Test Plan

## Scope
Validates KaliOS — Sonoma Edition (`1.0.0-rc1`) as a daily-use Kali Linux XFCE `4.20.8` desktop on Intel Core i3-1005G1 (`7.5 GiB` RAM, `1366×768`).

## Test Suites
| ID | Category | Test Scenario | Execution Method |
| :--- | :--- | :--- | :--- |
| UAT-01 | Daily Desktop | Core 6 daemons healthy, `0` zombies, `0` duplicates | Automated (`process_audit.sh`) |
| UAT-02 | Daily Desktop | Dynamic Island expand/collapse, 4 tabs, IPC status, `12×` tab cycle | Automated IPC |
| UAT-03 | Daily Desktop | Task View cold open, Exposé mode, IPC hide/quit | Automated IPC |
| UAT-04 | Daily Desktop | Control Center cold open, IPC status, clean quit | Automated IPC |
| UAT-05 | Daily Desktop | Live settings reload broadcast across all `6/6` daemons | Automated IPC |
| UAT-06 | Gestures | 3-finger swipe up / left / right | Live observed (`gesture_daemon.log`) |
| UAT-07 | Gestures | 4-finger swipe up (`task-view`) | Live observed (`gesture_daemon.log`) |
| UAT-08 | Gestures | 4-finger swipe down (`app-expose`) & left/right (workspaces) | Manual laptop test |
| UAT-09 | Daily Desktop | Dock autohide, launch bounce, Status Pill workspace dots | Manual laptop test |
| UAT-10 | Compatibility | Verify installed apps (`firefox-esr`, `google-chrome`, `qterminal`, `thunar`, `mousepad`, `kali` tools) | Automated `command -v` + manual launch |
| UAT-11 | Compatibility | Media players (`vlc`, `mpv`, `spotify`) | Check availability (`NOT TESTED` if missing) |
| UAT-12 | Recovery | Single-daemon quit + `start.sh` recovery, stale socket, corrupt JSON, `/tmp` backup restore | Automated controlled tests |
| UAT-13 | Packaging | Clean `releases/v1.0.0/` tarball extraction, `SHA256SUMS`, `32/32` unit tests | Automated `/tmp` sandbox |
| UAT-14 | Lifecycle | Cold boot, warm reboot, logout/login autostart, suspend/resume | Manual laptop test |
| UAT-15 | Display | Browser scrolling, video tearing/flicker, external monitor hot-plug | Manual laptop test |
| UAT-16 | Hardware | Interactive Wi-Fi reconnect, BT pair, Power dialog, lock/unlock, battery discharge | Manual laptop test |
