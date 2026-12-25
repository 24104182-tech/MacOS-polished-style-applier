# KaliOS — Sonoma Edition · Post-Release Phase 2 Test Results

## Automated Unit & Integration Tests
- **Command:** `python3 -W default -m unittest discover -s tests -v`
- **Result:** **`Ran 32 tests in 4.336s — OK`** (`0` failures, `0` errors, `0` skipped, `0` warnings).
- **New P2 test module (`tests/test_post_release_p2.py`, 8 tests):**
  1. `test_refactored_module_imports` — PASS (imports all 8 extracted submodules + `dynamic_island.main`)
  2. `test_local_album_art_rejects_remote_urls` — PASS
  3. `test_control_center_accent_css` — PASS
  4. `test_validate_ipc_message_rejects_malformed_inputs` — PASS
  5. `test_unix_ipc_server_roundtrip_permissions_and_malformed` — PASS (`0600` mode, reload, bogus action, malformed JSON, debounce, idle target)
  6. `test_restart_required_change_detection` — PASS
  7. `test_config_schema_consistency_and_critical_level` — PASS (`use_liquid_dock`, `CRITICAL`, corrupt backup)
  8. `test_structured_logging_idempotent_and_levels` — PASS

## Live Runtime Validation
| Check | Result | Evidence |
| :--- | :---: | :--- |
| Config key consistency | **PASS** | `135/135` identical keys across `default_config.json`, `settings.json`, and `~/.config/kalios-sonoma/settings.json` |
| Process audit | **PASS** | `6` core daemons running, `duplicate issues: 0`, `ZOMBIES=0` |
| Compositor health | **PASS** | `Picom v13`, `1` instance, `xfwm4 use_compositing=false` |
| Live reload broadcast (`6/6`) | **PASS** | All 6 (`dynamic_island`, `liquid_dock`, `status_pill`, `control_center`, `task_view`, `evdev_daemon`) returned `{'ok': True, 'status': 'reloaded'}` |
| Malformed IPC live test | **PASS** | `DI_MALFORMED: {"ok": false, "error": "malformed JSON: ..."}` |
| Socket permissions | **PASS** | All active sockets `srw-------` (`0600`) |
| Overlay clean shutdown | **PASS** | `CC_QUIT: {'ok': True}`, `TV_QUIT: {'ok': True}` (back to `0 KB` idle) |
| Physical 4-finger gesture | **PASS** *(observed in log)* | `gesture_daemon.log`: `19:39:52,853 [INFO] kalios.evdev_daemon: 4-finger swipe up -> task-view` |
| Security / listeners | **PASS** | `0` KaliOS network listeners (`PID 2808` = stock `wsdd`) |
| Regression bug caught & fixed | **PASS** | First P2 restart caught missing `RUNTIME_DIR` import in `dynamic_island/main.py`; fixed in `84f1583` + covered by test |
| Logout / Reboot autostart | **NOT TESTED** | Manual user check required |
| Suspend / Resume | **NOT TESTED** | Destructive to active session |
| External display hot-plug | **NOT TESTED** | Only `eDP-1` connected |
| Browser scroll / video tearing | **NOT TESTED** | Subjective visual inspection |
