# KaliOS — Sonoma Edition · User Acceptance Test Results

**Date:** 2026-12-25 +05:30 · **Branch:** `release/v1.0.0-rc1`

| ID | Scenario | Status | Recorded Evidence |
| :--- | :--- | :---: | :--- |
| UAT-01 | Core 6 daemons, `0` zombies, `0` dupes | **PASS** | `COUNT=6 TOTAL_MB=440.2 PY_MB=320.2`, `duplicate issues: 0`, `ZOMBIES=0` |
| UAT-02 | Dynamic Island expand/tab/collapse + `12×` cycle | **PASS** | `DI_12X_TAB_DELTA_MB=+0.00`, `DI_MALFORMED` rejected cleanly |
| UAT-03 | Task View cold open, Exposé, idle reap & relaunch | **PASS** | `TASK_VIEW_COLD_READY_MS=425`, auto-reaped & relaunched (`53407 → 57598`) |
| UAT-04 | Control Center cold open & quit | **PASS** *(slow cold start noted)* | `CONTROL_CENTER_COLD_READY_MS=2290`; exited cleanly (`BOTH_EXITED_CLEANLY`) |
| UAT-05 | Live `6/6` IPC settings reload | **PASS** | `RELOAD_ALL_6_MS=8.1`, all 6 returned `reloaded` |
| UAT-06 | 3-finger swipe up / left / right | **PASS** | Multiple live events in `gesture_daemon.log` (`19:39–20:06`) |
| UAT-07 | 4-finger swipe up → `task-view` | **PASS** | `gesture_daemon.log`: `19:39:52,853 [INFO] 4-finger swipe up -> task-view` |
| UAT-08 | 4-finger swipe down / left / right | **NOT TESTED** | Awaiting user physical swipe confirmation |
| UAT-09 | Dock autohide/bounce, Status Pill ws dots, `?`/`◐` | **PARTIAL** | Software/IPC/unit checks **PASS**; visual confirmation pending |
| UAT-10 | Core apps & Kali tools installed | **PASS** | `firefox-esr`, `google-chrome`, `chromium`, `qterminal`, `thunar`, `mousepad`, `xfce4-appfinder`, `pavucontrol`, `blueman-manager`, `nm-connection-editor`, `nmap`, `tcpdump`, `wireshark`, `hydra`, `sqlmap`, `msfconsole` present |
| UAT-11 | External media players (`vlc`, `mpv`, `spotify`) | **NOT TESTED** | Not installed on host (`MISSING`) |
| UAT-12 | Controlled failure & recovery suite | **PASS** | `PILL_RECOVERED: 48887 -> 58428`, stale socket, corrupt JSON, backup restore **PASS** |
| UAT-13 | Release package `/tmp` sandbox check | **PASS** | `SHA256SUMS OK`, `CLEAN_NO_FORBIDDEN_FILES`, `32/32` tests **PASS** |
| UAT-14 | Cold boot, warm reboot, login, suspend/resume | **NOT TESTED** | Requires physical user session lifecycle |
| UAT-15 | Browser scrolling, video tearing, external monitor | **NOT TESTED** | Subjective visual / no secondary monitor connected |
| UAT-16 | Interactive Wi-Fi, BT pair, Power, lock/unlock | **NOT TESTED** | Avoided disruptive actions on live session |

**Automated Test Summary:** `32/32` passed (`0` failed, `0` errors, `0` warnings).
