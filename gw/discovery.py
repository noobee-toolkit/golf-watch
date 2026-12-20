"""Discovery: find channels around the core ones, each with a reason you can read.

Signals (all free):
- collab graph: @handles and youtube.com/@ links in titles and descriptions of videos already in the library
- competition producers: channels that post numbered episodes of a known competition
- series search hits: channels that turned up in the daily competition searches

Strong suggestions (3+ separate videos pointing at them) are pulled into the library as group "discovered":
their videos stay out of Home and appear on the Suggested shelf until you follow them on a device.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import db
from .models import Channel, Setting, Video

HANDLE_RX = re.compile(r"(?:youtube\.com/@|(?<![\w.])@)([A-Za-z0-9][A-Za-z0-9._-]{2,29})")
NOT_CHANNELS = {"gmail", "outlook", "hotmail", "yahoo", "icloud", "instagram", "tiktok", "twitter", "x", "threads",
                "facebook", "snapchat", "linktr", "discord", "patreon", "everyone", "here", "all"}
STRONG = 3


def _known_handles(s: Session) -> set[str]:
    known = set()
    for c in s.scalars(select(Channel)):
        for n in (c.name or "",):
            known.add(n.lower().lstrip("@").replace(" ", ""))
    return known


def collab_graph(s: Session) -> list[dict]:
    """Handles mentioned in our videos that we don't follow yet, with who mentions them."""
    known = _known_handles(s)
    hits: dict[str, set] = defaultdict(set)
    by: dict[str, Counter] = defaultdict(Counter)
    for vid, ch, title, desc in s.execute(select(Video.id, Video.channel_name, Video.title, Video.description)):
        text = f"{title}\n{(desc or '')[:1500]}"
        for h in {m.group(1).rstrip("._-") for m in HANDLE_RX.finditer(text)}:
            hl = h.lower()
            if hl in known or hl in NOT_CHANNELS or hl.isdigit() or "." in hl and hl.split(".")[-1] in ("com", "co", "uk"):
                continue
            hits[hl].add(vid)
            by[hl][ch] += 1
    out = []
    squash = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    for h, vids in hits.items():
        chans = by[h]
        hs = squash(h)
        if len(vids) < 2 or (hs.startswith("uc") and len(hs) == 24):
            continue
        # a channel's own boilerplate (its other accounts, its sponsors) mentions from one channel only
        others = [c for c in chans if not (hs[:6] in squash(c) or squash(c)[:6] in hs)]
        if len(others) < 2:
            continue
        chans = Counter({c: chans[c] for c in others})
        top = ", ".join(n for n, _ in chans.most_common(3))
        out.append({"handle": h, "videos": len(vids), "channels": len(chans),
                    "reason": f"mentioned in {len(vids)} videos by {top}", "strong": len(vids) >= STRONG and len(chans) >= 2})
    out.sort(key=lambda x: (-x["videos"], -x["channels"]))
    return out


def save(s: Session) -> dict:
    """Store suggestions for the pull plan (which resolves and fetches the strong ones) and for the app."""
    g = collab_graph(s)
    s.merge(Setting(key="suggested_handles", value=g[:200]))
    return {"suggested": len(g), "strong": sum(1 for x in g if x["strong"])}


def suggested_channels(s: Session) -> list[dict]:
    """Discovered channels already in the library, with their reason, for the Suggested shelf."""
    reasons = {x["handle"]: x["reason"] for x in (db.get_setting(s, "suggested_handles") or [])}
    out = []
    for c in s.scalars(select(Channel).where(Channel.group == "discovered")):
        vids = list(s.scalars(select(Video).where(Video.channel_id == c.id, Video.is_short.is_(False))
                              .order_by(Video.published.desc().nulls_last()).limit(6)))
        out.append({"id": c.id, "name": c.name, "reason": reasons.get((c.name or "").lower(), "found around your channels"),
                    "videos": vids})
    return out
