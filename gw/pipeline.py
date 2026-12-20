"""The fetch-and-sort jobs. Run on a schedule by `python -m gw worker`, or one at a time from the CLI."""
from __future__ import annotations

import logging
from datetime import datetime

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from . import feeds, sponsorblock, ytapi
from .classify import classify
from .models import Channel, Person, SponsorSegment, Video
from .people import tag_video

log = logging.getLogger("gw")


def upsert_videos(s: Session, ch: Channel, items: list[dict], people: list[Person]) -> int:
    n = 0
    for it in items:
        v = s.get(Video, it["id"])
        if v:
            if it.get("description") and not v.description:
                v.description = it["description"]
            continue
        v = Video(id=it["id"], channel_id=ch.id, channel_name=ch.name, title=it["title"],
                  description=it.get("description"), published=it.get("published"),
                  kind=classify(it["title"], ch.group))
        s.add(v)
        tag_video(s, v, people)
        n += 1
    return n


def fetch_feeds(s: Session, client: httpx.Client | None = None) -> int:
    """Every 15-30 minutes: the latest uploads from each enabled channel. Free, no quota."""
    client = client or httpx.Client(timeout=20)
    people = list(s.scalars(select(Person)))
    total = 0
    for ch in s.scalars(select(Channel).where(Channel.enabled.is_(True), ~Channel.id.startswith("?"))):
        try:
            total += upsert_videos(s, ch, feeds.fetch_feed(ch.id, client), people)
            ch.last_fetched = datetime.utcnow()
        except httpx.HTTPError as e:
            log.warning("feed %s failed: %s", ch.name, e)
    return total


def backfill(s: Session, max_per_channel: int = 300) -> int:
    """Back catalogues through the Data API (about 1 unit per 50 videos)."""
    client = httpx.Client(timeout=30)
    people = list(s.scalars(select(Person)))
    total = 0
    for ch in s.scalars(select(Channel).where(Channel.enabled.is_(True), ~Channel.id.startswith("?"))):
        total += upsert_videos(s, ch, ytapi.uploads(client, ch.id, max_per_channel), people)
        s.flush()
    return total


def fill_details(s: Session, limit: int = 20000) -> int:
    """Durations and full descriptions for videos that lack them."""
    client = httpx.Client(timeout=30)
    from sqlalchemy import or_
    ids = list(s.scalars(select(Video.id).where(or_(Video.duration_s.is_(None), Video.description.is_(None))).limit(limit)))
    got = ytapi.details(client, ids)
    for vid, d in got.items():
        v = s.get(Video, vid)
        v.duration_s = d["duration_s"]
        v.description = v.description or d["description"] or ""
        v.is_short = d["duration_s"] <= 180
    return len(got)


def resolve_channels(s: Session) -> dict:
    """Replace placeholder channels (from the research import) with real YouTube channel ids."""
    client = httpx.Client(timeout=30)
    done, missing = 0, []
    for ch in list(s.scalars(select(Channel).where(Channel.id.startswith("?")))):
        found = ytapi.resolve_channel(client, ch.name)
        if not found:
            missing.append(ch.name)
            continue
        real = s.get(Channel, found["id"])
        if not real:
            real = Channel(id=found["id"], name=ch.name, group=ch.group, region=ch.region,
                           universe_id=ch.universe_id, enabled=ch.enabled)
            s.add(real)
            s.flush()
        s.execute(update(Video).where(Video.channel_id == ch.id).values(channel_id=real.id))
        s.delete(ch)
        done += 1
    return {"resolved": done, "not_found": missing}


def refresh_sponsor_segments(s: Session, days: int = 30) -> int:
    """SponsorBlock times for recent videos (segments get added by the community over the first days)."""
    client = httpx.Client(timeout=15)
    cutoff = datetime.utcnow().timestamp() - days * 86400
    n = 0
    for v in s.scalars(select(Video).where(Video.published.is_not(None))):
        if v.published.timestamp() < cutoff:
            continue
        segs = sponsorblock.segments(v.id, client)
        s.query(SponsorSegment).filter_by(video_id=v.id).delete()
        for seg in segs:
            s.add(SponsorSegment(video_id=v.id, **seg))
        n += len(segs)
    return n
