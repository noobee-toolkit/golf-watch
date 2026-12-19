"""Courses: which course a video was played at, and where each hole starts in it."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Course, HoleClip, Video
from .people import _norm, _rx

# "Hole 1 – 3:12", "3:12 Hole 1", "H17 1:02:33", "17th hole 45:10", "Hole 7 (Par 3) 21:05"
_CHAPTER = re.compile(r"(?i)(?:(\d{1,2}:\d\d(?::\d\d)?)\s*[-–—:|]?\s*(?:hole|h)\s*#?\s*(\d{1,2})\b|"
                      r"(?:hole|h)\s*#?\s*(\d{1,2})\b(?:st|nd|rd|th)?[^\n]{0,25}?(?<!\d)(\d{1,2}:\d\d(?::\d\d)?)|"
                      r"(\d{1,2}:\d\d(?::\d\d)?)\s*[-–—:|]?\s*(\d{1,2})(?:st|nd|rd|th)\s+hole|"
                      r"(\d{1,2})(?:st|nd|rd|th)\s+hole[^\n]{0,25}?(?<!\d)(\d{1,2}:\d\d(?::\d\d)?))")


def _secs(ts: str) -> int:
    n = 0
    for p in ts.split(":"):
        n = n * 60 + int(p)
    return n


def hole_chapters(description: str) -> dict[int, int]:
    """Hole number -> start second, from timestamped chapter lines."""
    out: dict[int, int] = {}
    for line in (description or "").splitlines():
        m = _CHAPTER.search(line)
        if not m:
            continue
        g = m.groups()
        pairs = [(g[1], g[0]), (g[2], g[3]), (g[5], g[4]), (g[6], g[7])]
        hole, ts = next((h, t) for h, t in pairs if h and t)
        h = int(hole)
        if 1 <= h <= 18 and h not in out:
            out[h] = _secs(ts)
    return out if len(out) >= 3 else {}  # a single "hole 1" mention is not a chapter list


def find_course(text: str, courses: list[Course]) -> Course | None:
    t = _norm(text or "")
    best, best_len = None, 0
    for c in courses:
        for term in [c.name, *(c.aliases or [])]:
            if term and len(term) >= 4 and _rx(term).search(t) and len(term) > best_len:
                best, best_len = c, len(term)
    return best


def seed_courses(s: Session, path: Path) -> int:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    n = 0
    for c in data["courses"]:
        if not s.scalar(select(Course).where(Course.name == c["name"])):
            s.add(Course(name=c["name"], country=c.get("country"), aliases=c.get("aliases", [])))
            n += 1
    return n


def link_courses(s: Session) -> dict:
    courses = list(s.scalars(select(Course)))
    linked = clips = 0
    for v in s.scalars(select(Video).where(Video.kind.notin_(["gear", "lesson", "podcast"]))):
        if v.course_id is None:
            c = find_course(f"{v.title}\n{(v.description or '')[:600]}", courses)
            if c:
                v.course_id = c.id
                linked += 1
        holes = hole_chapters(v.description or "")
        if holes and not s.scalar(select(HoleClip.id).where(HoleClip.video_id == v.id).limit(1)):
            starts = sorted(holes.items(), key=lambda kv: kv[1])
            for i, (h, st) in enumerate(starts):
                end = starts[i + 1][1] if i + 1 < len(starts) else None
                s.add(HoleClip(video_id=v.id, course_id=v.course_id, hole=h, start=st, end=end))
                clips += 1
    return {"videos_linked": linked, "hole_clips": clips}


def geocode(s: Session, pause: float = 1.1) -> int:
    """Coordinates from OpenStreetMap's Nominatim (free; one request a second, as its rules ask)."""
    c = httpx.Client(timeout=20, headers={"User-Agent": "golf-watch-personal/1.0"})
    n = 0
    for course in s.scalars(select(Course).where(Course.lat.is_(None))):
        r = c.get("https://nominatim.openstreetmap.org/search",
                  params={"q": f"{course.name} golf {course.country or ''}", "format": "json", "limit": 1})
        if r.ok and r.json():
            hit = r.json()[0]
            course.lat, course.lon = float(hit["lat"]), float(hit["lon"])
            n += 1
        time.sleep(pause)
    return n
