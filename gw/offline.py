"""Offline copies (personal build only). Downloading breaks YouTube's terms, so it is off unless
GW_OFFLINE=on, one video at a time, and only for videos you choose. The copy plays in the app's own
player, which is what allows frame-by-frame stepping for studying swings."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from sqlalchemy.orm import Session

from . import config
from .models import OfflineCopy

DIR = config.ROOT / "data" / "offline"


def enabled() -> bool:
    return os.environ.get("GW_OFFLINE", "off") == "on"


def download(s: Session, video_id: str, max_height: int = 1080) -> OfflineCopy:
    if not enabled():
        raise RuntimeError("Offline copies are off. Set GW_OFFLINE=on in .env (personal use only).")
    exe = shutil.which("yt-dlp")
    if not exe:
        raise RuntimeError("yt-dlp is not installed (pip install yt-dlp); ffmpeg is needed to merge video and audio")
    DIR.mkdir(parents=True, exist_ok=True)
    out = DIR / f"{video_id}.mp4"
    subprocess.run([exe, "-f", f"bv*[height<={max_height}][ext=mp4]+ba[ext=m4a]/b[height<={max_height}]",
                    "--merge-output-format", "mp4", "-o", str(out), f"https://www.youtube.com/watch?v={video_id}"],
                   check=True, timeout=3600)
    copy = s.get(OfflineCopy, video_id) or OfflineCopy(video_id=video_id, path=str(out))
    copy.path, copy.bytes = str(out), out.stat().st_size
    s.merge(copy)
    return copy


def remove(s: Session, video_id: str) -> None:
    copy = s.get(OfflineCopy, video_id)
    if copy:
        Path(copy.path).unlink(missing_ok=True)
        s.delete(copy)
