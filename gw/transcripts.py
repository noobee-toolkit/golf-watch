"""Transcripts from YouTube's own captions, fetched with yt-dlp (personal build only).

This breaks YouTube's terms of service, so it is kept slow (one video at a time, with a pause)
and off by default; turn it on with GW_TRANSCRIPTS=ytdlp. The risk is to your own access.
Only the opening and closing minutes are kept: players/format/course are said early,
the result and the next-part pointer late.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import config

_TS = re.compile(r"(\d+):(\d\d):(\d\d)\.(\d+)\s+-->")
_TAG = re.compile(r"<[^>]+>")


def parse_vtt(text: str) -> list[tuple[float, str]]:
    """(start seconds, line) with the rolling duplicates of auto-captions removed."""
    out, t, seen_last = [], 0.0, ""
    for line in text.splitlines():
        m = _TS.match(line)
        if m:
            h, mi, s, ms = m.groups()
            t = int(h) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000
            continue
        line = _TAG.sub("", line).strip()
        if not line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or line == seen_last:
            continue
        if out and out[-1][1] == line:
            continue
        out.append((t, line))
        seen_last = line
    return out


def window(lines: list[tuple[float, str]], duration_s: int | None) -> dict:
    head_s, tail_s = config.TRANSCRIPT_HEAD_MIN * 60, config.TRANSCRIPT_TAIL_MIN * 60
    end = duration_s or (lines[-1][0] if lines else 0)
    head = " ".join(l for t, l in lines if t <= head_s)
    tail = " ".join(l for t, l in lines if t >= end - tail_s)
    return {"head": head, "tail": tail}


def fetch(video_id: str, pause_s: float = 8.0) -> list[tuple[float, str]] | None:
    if os.environ.get("GW_TRANSCRIPTS", "off") != "ytdlp":
        raise RuntimeError("Transcripts are off. Set GW_TRANSCRIPTS=ytdlp in .env to use yt-dlp (personal use).")
    exe = shutil.which("yt-dlp")
    if not exe:
        raise RuntimeError("yt-dlp is not installed (pip install yt-dlp)")
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([exe, "--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", "en.*,en",
                        "--sub-format", "vtt", "-o", str(Path(d) / "%(id)s.%(ext)s"),
                        f"https://www.youtube.com/watch?v={video_id}"],
                       check=False, capture_output=True, timeout=120)
        time.sleep(pause_s)
        files = sorted(Path(d).glob("*.vtt"), key=lambda p: ("orig" in p.name, len(p.name)))
        if not files:
            return None
        return parse_vtt(files[0].read_text(encoding="utf-8", errors="ignore"))
