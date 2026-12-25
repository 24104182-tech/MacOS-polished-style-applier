# KaliOS — Sonoma Edition · User Experience Audit

## Strengths (Verified)
- **Cohesive macOS-inspired dark glass aesthetics:** WhiteSur Dark synced across GTK 3, GTK 4, `xsettings`, `qt5ct`, and `qt6ct` (`WhiteSur-dark`), with `Inter 10` typography and amber / wallpaper-adaptive accents.
- **Uncluttered full-screen usability:** Synchronized trio reveal/tuck (Dynamic Island, Status Pill, Liquid Glass Dock) stays out of the way of maximized and fullscreen apps while revealing cleanly together on edge hover.
- **Fast Task View & gesture ergonomics:** Real-world `gesture_daemon.log` shows the user repeatedly using 3-finger swipe up (`19:40`, `19:41`, `19:51`, `19:52`, `19:56`, `19:57`, `20:05`, `20:06`) and 4-finger swipe up (`19:39:52`), confirming reliable, natural daily navigation. Task View cold-opens in **`425ms`**.
- **Discoverability:** `?` button in Control Center opens `ShortcutsCheatSheet` immediately with zero warnings; `◐` toggles Amber ↔ Wallpaper accent live.
- **Safe failure feedback:** Malformed JSON configs preserve `.json.corrupt` backups and fall back cleanly to defaults; Settings UI explicitly names restart-required keys and applies live settings off the UI thread.

## Minor Friction Points Identified
1. **Control Center cold-open latency (`2.29s`):** Because on-demand idle reap exits `control_center.main` after `180s` hidden to save ~`90 MB` RAM, the first cold open after 3 minutes takes `~2.29s` (subsequent warm opens are instant). *Workaround:* enable `system.preload_overlays: true` if instant first-click matters more than ~`90 MB` idle RAM.
2. **Shutdown latency on `control_center.main`:** Takes `~0.9–1.2s` to exit after `quit` while background status threads finish cleanly (no crash or zombie).
3. **Media players missing:** `vlc`/`mpv`/`spotify` are not installed, so album art & MPRIS playback controls remain idle by default (fallback gradient renders cleanly).
4. **No hot corners / live workspace thumbnails:** Intentionally omitted as P3 experimental features to preserve simplicity and RAM on Intel i3-1005G1.
