"""System action helpers for Dynamic Island (launch, Wi-Fi, Bluetooth, audio, media)."""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from typing import Callable, List

from core.process_manager import spawn_detached

logger = logging.getLogger("kalios.dynamic_island.actions")


def launch_cmd(cmd: List[str]) -> bool:
    if cmd and shutil.which(cmd[0]):
        return spawn_detached(cmd) is not None
    return False


def toggle_wifi_radio(on_complete: Callable[[], None]) -> None:
    if not shutil.which("nmcli"):
        return
    try:
        out = subprocess.run(
            ["nmcli", "radio", "wifi"],
            stdout=subprocess.PIPE,
            text=True,
            timeout=2.0,
            check=False,
        ).stdout.strip().lower()
        nxt = "off" if out == "enabled" else "on"
        subprocess.run(
            ["nmcli", "radio", "wifi", nxt],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3.0,
            check=False,
        )
        time.sleep(0.35)
        on_complete()
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Wi-Fi radio toggle failed: %s", exc)


def run_media_action(media_mon, action: str, on_complete: Callable[[], None]) -> None:
    if action == "play":
        media_mon.play_pause()
    elif action == "next":
        media_mon.next_track()
    elif action == "prev":
        media_mon.previous_track()
    time.sleep(0.15)
    on_complete()
