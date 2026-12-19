"""Loads the Dec 2026 research set (6,179 videos from your ~85 golf subscriptions) and seed lists."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .classify import KINDS, classify
from .models import Channel, Person, Universe, Video

# research labels -> app kinds
GROUP_MAP = {"tour_media": "media", "instruction_gear": "lessons", "creator": "creator"}
KIND_MAP = {"tour_highlights": "tour", "course_vlog_travel": "course_vlog", "event_episode": "event_episode", "one_off_match": "match", "match": "match",
            "multi_part": "multipart", "multipart": "multipart", "series": "multipart", "break_x": "break_x",
            "course_vlog": "course_vlog", "trip": "course_vlog", "lesson": "lesson", "gear": "gear",
            "tour": "tour", "podcast": "podcast"}
_AGO = re.compile(r"(\d+)\s*(second|minute|hour|day|week|month|year|[smhdwy])", re.I)
_UNIT_DAYS = {"s": 1 / 86400, "second": 1 / 86400, "m": 30, "minute": 1 / 1440, "h": 1 / 24, "hour": 1 / 24,
              "d": 1, "day": 1, "w": 7, "week": 7, "month": 30, "y": 365, "year": 365}


def placeholder_channel_id(name: str) -> str:
    return "?" + hashlib.sha1(name.encode()).hexdigest()[:20]


def parse_length(s: str | None) -> int | None:
    if not s or not re.fullmatch(r"\d+(:\d\d){1,2}", s.strip()):
        return None
    secs = 0
    for part in s.strip().split(":"):
        secs = secs * 60 + int(part)
    return secs


def parse_ago(s: str | None, saved_at: datetime) -> datetime | None:
    m = _AGO.search(s or "")
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2).lower()
    unit = unit if unit in _UNIT_DAYS else unit.rstrip("s")
    if unit == "m" and "min" in (s or "").lower():
        unit = "minute"
    return saved_at - timedelta(days=n * _UNIT_DAYS.get(unit, 0))


def import_research(s: Session, path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    saved_at = datetime.fromisoformat(data["savedAt"].replace("Z", "+00:00")).replace(tzinfo=None)
    cols = data["cols"]
    channels: dict[str, Channel] = {c.name: c for c in s.scalars(select(Channel))}
    new_v = 0
    for row in data["rows"]:
        r = dict(zip(cols, row))
        name = r.get("channel") or "Unknown"
        ch = channels.get(name)
        if not ch:
            ch = Channel(id=placeholder_channel_id(name), name=name,
                         group=GROUP_MAP.get(r.get("group") or "creator", "creator"))
            s.add(ch)
            channels[name] = ch
        if s.get(Video, r["id"]):
            continue
        kind = KIND_MAP.get(r.get("kind") or "") or classify(r.get("title", ""), ch.group)
        if ch.group == "tour" and kind in ("other", "match", "event_episode"):
            kind = "tour"
        s.add(Video(id=r["id"], channel_id=ch.id, channel_name=name, title=r.get("title", ""),
                    published=parse_ago(r.get("ago"), saved_at), duration_s=parse_length(r.get("length")),
                    kind=kind if kind in KINDS else "other"))
        new_v += 1
    s.flush()
    seed_file = Path(__file__).resolve().parent.parent / "seeds" / "seed.json"
    if seed_file.exists():
        apply_channel_flags(s, json.loads(seed_file.read_text(encoding="utf-8")))
    return {"videos_added": new_v, "channels": len(channels)}


def apply_channel_flags(s: Session, data: dict) -> None:
    """UK region, tour channels and universes from seed.json (safe to run again)."""
    tour = set(data.get("tour_channels", []))
    for ch in s.scalars(select(Channel)):
        if ch.name in data.get("uk_channels", []):
            ch.region = "UK"
        if ch.name in tour and ch.group != "tour":
            ch.group = "tour"
            for v in s.scalars(select(Video).where(Video.channel_id == ch.id, Video.kind.in_(["other", "match", "event_episode"]))):
                v.kind = "tour"
        uname = data.get("channel_universes", {}).get(ch.name)
        if uname:
            ch.universe_id = s.scalar(select(Universe.id).where(Universe.name == uname))


def seed(s: Session, path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for u in data.get("universes", []):
        if not s.scalar(select(Universe).where(Universe.name == u)):
            s.add(Universe(name=u))
    for p in data.get("people", []):
        name, aliases = (p, []) if isinstance(p, str) else (p["name"], p.get("aliases", []))
        if not s.scalar(select(Person).where(Person.name == name)):
            s.add(Person(name=name, aliases=aliases))
    s.flush()
    apply_channel_flags(s, data)
    return {"universes": len(data.get("universes", [])), "people": len(data.get("people", []))}
