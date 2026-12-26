# KaliOS — Sonoma Edition · Final User Experience Evaluation

- **Visual consistency:** Cohesive Sonoma/macOS dark glass design synced across GTK 3, GTK 4, `xsettings`, `qt5ct`, and `qt6ct` (`WhiteSur-dark`), `Inter 10` font, amber / wallpaper-adaptive accent mode, crisp right-side window buttons.
- **Interaction predictability:** Trio synchronized hover reveal/tuck keeps full-screen apps unobstructed while bringing Dynamic Island, Status Pill, and Liquid Glass Dock back together.
- **Touchpad & gesture usability:** Real hardware logs (`2026-12-26 10:56–11:00`) confirm natural daily use of 3-finger swipes (Up/Down) and **all 4 four-finger gestures** (Up/Down/Left/Right). *Usability note:* left → `next-desktop` / right → `prev-desktop` follows macOS natural swipe direction — confirm whether you prefer natural or reversed direction.
- **Discoverability:** `?` button in Control Center launches zero-warning `ShortcutsCheatSheet`; `◐` switches Amber ↔ Follow Wallpaper live.
- **Error feedback & recovery:** Corrupt JSON configs are preserved as `.json.corrupt` instead of wiped; Settings explicitly names restart-required keys; `kalios-doctor` reports plain `PASS`/`WARNING`/`FAIL`.
- **Known minor UX tradeoff:** Control Center cold open after `180s` idle takes `2.29s` (`BUG-UAT-01`; warm open is instant).
- **Pending subjective confirmation:** Browser scrolling, video playback tearing/flicker, Dock launch bounce feel, and suspend/resume smoothness.
