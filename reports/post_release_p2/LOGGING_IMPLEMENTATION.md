# KaliOS — Sonoma Edition · Structured Logging Implementation

## Design (`core/logging_config.py`)
- **Format:** `%(asctime)s [%(levelname)s] %(name)s: %(message)s`
- **Supported levels:** `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` (validated in `core/config_manager.py` `CONSTRAINTS[("system", "log_level")]`).
- **Invalid fallback:** Any unknown level resolves safely to `INFO`.
- **Single-handler guarantee:** `configure_logging(component, level)` is idempotent — calling it multiple times never attaches duplicate handlers.
- **Zero extra disk writes / duplication:** All daemons launched by `core/process_manager.spawn_module()` already redirect stdout/stderr to `/run/user/1000/kalios-sonoma/<component>.log`, so `configure_logging()` writes strictly to `sys.stderr`.
- **Component naming:** Normalized under `kalios.<component>` (e.g., `kalios.dynamic_island`, `kalios.control_center`, `kalios.status_pill`, `kalios.liquid_dock`, `kalios.task_view`, `kalios.cursor_scaler`, `kalios.evdev_daemon`, `kalios.gesture_manager`, `kalios.settings`).
- **Security:** No Wi-Fi passwords, secrets, or raw user credentials are logged.

## Components Wired
- `dynamic_island/main.py`
- `control_center/main.py`
- `control_center/status_pill.py`
- `dock/liquid_dock.py`
- `task_view/main.py`
- `cursor_scaler/shake_cursor.py`
- `gestures/evdev_daemon.py`
- `gestures/gesture_manager.py`
- `settings_app/main.py`

## Live Verification
- All 7 log files present in `/run/user/1000/kalios-sonoma/` (`control_center.log`, `cursor_scaler.log`, `dynamic_island.log`, `gesture_daemon.log`, `liquid_dock.log`, `status_pill.log`, `task_view.log`).
- Post-fix runtime logs contain structured timestamps, component tags, and `0` errors (note: earlier pre-fix `NameError: RUNTIME_DIR` trace from initial P2 restart attempt was caught immediately, fixed in `84f1583`, and cleanly verified on restart).
- Sample verified output from `gesture_daemon.log`:
  - `2026-12-25 19:39:52,853 [INFO] kalios.evdev_daemon: 4-finger swipe up -> task-view`
  - `2026-12-25 19:50:14,012 [INFO] kalios.evdev_daemon: Reloaded gesture config live (enabled=True, debounce=420ms)`
