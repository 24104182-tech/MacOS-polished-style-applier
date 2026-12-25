# Customization Guide

You can customize everything from the GUI (`python3 -m settings_app.main`) or by editing `~/.config/kalios-sonoma/settings.json` and reloading via IPC.

## Common Tweaks

### Dynamic Island Geometry & Appearance
```json
"dynamic_island": {
  "width": 420,
  "height": 48,
  "expanded_width": 620,
  "expanded_height": 340,
  "corner_radius": 24,
  "top_margin": 10,
  "opacity": 0.90,
  "glass_tint": "#0B0D12",
  "use_24h_clock": false,
  "animations_enabled": true,
  "animation_speed": 1.0,
  "auto_collapse_seconds": 0,
  "monitor_index": -1
}
```
Set `monitor_index` to `0`, `1`, etc. to pin the island to a specific monitor (`-1` follows primary).

### Enable the Optional Floating Top Menu Bar
```json
"top_bar": {
  "enabled": true,
  "height": 30,
  "top_margin": 6,
  "side_margin": 12
}
```
Then run `./scripts/restart.sh`. If you also use the Dynamic Island at the same top edge, increase `dynamic_island.top_margin` to `42` so both float harmoniously without overlapping.

### Accent Color & Typography
Change `appearance.accent_color` to any 6-digit hex color (e.g. `#0A84FF` blue, `#BF5AF2` purple, `#30D158` green, `#FF375F` rose) and `appearance.font_family` (default `Inter`).

### Custom Wallpaper
Generate a 2560×1440 aurora wallpaper anytime:
```bash
python3 themes/wallpapers/generate_wallpaper.py ~/Pictures/sonoma.png 2560 1440
```

### Live Reload Without Restart
```bash
python3 -c 'from core.process_manager import send_ipc; print(send_ipc({"action": "reload"}))'
```
