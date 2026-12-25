# Configuration Reference

## Authoritative Config Hierarchy

1. **Defaults Schema:** `config/default_config.json` — defines every section, key, and safe default.
2. **Active User Config:** `~/.config/kalios-sonoma/settings.json` — authoritative runtime overrides; deep-merged over `default_config.json` and validated/clamped on load by `core/config_manager.py`.
3. **Repo Template:** `config/settings.json` — kept synced with `config/default_config.json` (not read directly at runtime).
4. **Corrupt File Recovery:** Malformed JSON is backed up to `settings.json.corrupt` and KaliOS boots safely with defaults.

## Key Sections & Defaults

| Section | Key | Default | Valid Range / Values | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `appearance` | `mode` | `"dark"` | `dark` / `light` | Theme polarity |
| `appearance` | `icon_theme_dark` | `"WhiteSur-dark"` | string | Dark icon theme |
| `appearance` | `auto_wallpaper_theme` | `true` | bool | Extract glass tint/accent/rim from wallpaper |
| `dynamic_island` | `width` / `height` | `420` / `48` | `220..900` / `32..96` | Collapsed pill dimensions |
| `dynamic_island` | `intellihide` | `true` | bool | Auto-tuck over overlapping/maximized windows |
| `dynamic_island` | `animations_enabled` | `true` | bool | Enable smooth 60Hz transitions |
| `effects` | `profile` | `"balanced"` | `performance` / `balanced` / `premium` | Compositor preset |
| `effects` | `blur_method` / `blur_strength` | `"dual_kawase"` / `4` | `dual_kawase`/`kernel`/`none`, `0..20` | Scoped blur on KaliOS glass only |
| `dock` | `hide_mode` | `"autohide"` | `none`/`intelligent`/`autohide`/`window-dodge` | Pointer-driven dock hiding |
| `dock` | `disable_xfce_panel` | `true` | bool | Retire legacy XFCE Panel 1 while Liquid Dock runs |
| `gestures` | `backend` | `"auto"` | `auto`/`touchegg`/`libinput-gestures`/`evdev`/`shortcuts` | Touchpad gesture engine |
| `gestures` | `threshold_px` / `debounce_ms` | `120` / `420` | `40..400` / `150..1500` | Swipe activation tuning |
| `task_view` | `preview_refresh_s` | `4.0` | `1.0..30.0` | Thumbnail cache TTL (seconds) |
| `control_center` | `position` | `"top-right"` | `top-right` / `bottom-right` | Dashboard anchor |
| `control_center` | `show_status_pill` | `true` | bool | Launch top-right status pill |
| `control_center` | `pill_intellihide` | `true` | bool | Protect right-side window controls on maximize |
| `control_center` | `width` | `640` | `280..760` | Dashboard width (px) |
| `system` | `preload_overlays` | `false` | bool | Keep Task View & Control Center resident at login |
| `system` | `overlay_idle_exit_s` | `180` | `0..3600` | Seconds hidden before on-demand overlay exits (`0` = never) |
| `system` | `restore_xfwm_compositor_on_fail` | `true` | bool | Safety fallback if Picom fails |

## Switching Picom Profiles via CLI

```bash
python3 -m compositor.compatibility --profile performance
python3 -m compositor.compatibility --profile balanced
python3 -m compositor.compatibility --profile premium
```

## Backup Rotation

- `core/theme_manager.py` preserves the **earliest** `pre_apply_*.json` baseline plus the **latest 8** snapshots automatically.
