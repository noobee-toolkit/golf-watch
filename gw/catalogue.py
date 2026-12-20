"""Full back catalogues: write the pull plan, then load what tools/catalogue_pull.py fetched."""
from __future__ import annotations

import gzip
import json
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import series
from .classify import classify
from .models import Channel, Person, Setting, Universe, Video
from .people import tag_video

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "data/import/plan.json"

EXTRA_HANDLES = {  # more sources; unknown handles are skipped by the pull
    "InternetInvitational": "creator", "YourGolfTour": "creator", "GoodGoodExtra": "creator", "GoodGoodGirls": "creator",
    "ForePlayPod": "creator", "GolfSidekick": "creator", "erikanderslang": "creator", "kyleberkshire": "creator",
    "TishaAlyn": "creator", "BigWedgeGolf": "creator", "EricCogornoGolf": "creator", "DanRappGolf": "creator",
    "GolfMates": "creator", "JoshKelleyGolf": "creator", "GabbyGolfGirl": "creator", "WesleyBryanGolf": "creator",
    "MytchGatesGolf": "creator", "fatperezgolf": "creator", "TubesGolf": "creator", "TheGolfersJournal": "media",
    "NoLayingUp": "media", "LIVGolf": "tour", "TGLgolf": "tour", "TheOpen": "tour", "LPGA": "tour",
    "PGATOURChampions": "tour", "KornFerryTour": "tour", "SixPackGolfTour": "creator", "braddalkegolf": "creator",
    "AsianTourTV": "tour", "SolheimCup": "tour", "PresidentsCup": "tour", "HotelPlannerTour": "tour",
    # partners: broad channels that co-publish competitions; only competition videos are kept from these
    "barstoolsports": "partner",
}
SEARCHES = ["Internet Invitational episode", "Your Golf Tour YGT episode", "YGT Event", "Creator Classic golf",
            "Two-Man YouTube Golf Tournament", "UK Creator Major golf", "Good Good Major", "Break 50 golf"]
UNIVERSE_CHANNELS = {"internetinvitational": "Internet Invitational", "internet invitational": "Internet Invitational",
                     "yourgolftour": "YGT (Your Golf Tour)", "your golf tour": "YGT (Your Golf Tour)"}


def write_plan(s: Session, mode: str = "full") -> Path:
    """mode full: every channel's whole back catalogue (weekly). mode recent: each channel's latest 50 (daily)."""
    from . import db, discovery
    discovery.save(s)
    chans = [{"id": c.id, "name": c.name, "group": c.group}
             for c in s.scalars(select(Channel).where(Channel.enabled.is_(True), ~Channel.id.startswith("?")))]
    extra = dict(EXTRA_HANDLES)
    for x in (db.get_setting(s, "suggested_handles") or [])[:25]:
        if x.get("strong"):
            extra.setdefault(x["handle"], "discovered")
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps({"mode": mode, "channels": chans, "extra_handles": extra,
                                "searches": SEARCHES if mode == "full" else SEARCHES[:4],
                                "full_groups": ["creator", "lessons", "discovered"],
                                "recent_days": {"tour": 730, "media": 730, "partner": 730}}))
    return PLAN


def _dur(iso: str | None) -> int | None:
    if not iso:
        return None
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return None
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def _ts(x: str | None) -> datetime | None:
    if not x:
        return None
    try:
        return datetime.fromisoformat(x.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def load(s: Session, path: Path) -> dict:
    data = json.load(gzip.open(path, "rt", encoding="utf-8"))
    people = list(s.scalars(select(Person)))
    unis = {u.name: u for u in s.scalars(select(Universe))}
    known = {c.id: c for c in s.scalars(select(Channel))}
    added_ch = 0
    for c in data["channels"]:
        if c["id"] not in known:
            ch = Channel(id=c["id"], name=c["name"], group=c["group"], enabled=True)
            s.add(ch); known[c["id"]] = ch; added_ch += 1
        ch = known[c["id"]]
        u = UNIVERSE_CHANNELS.get((ch.name or "").lower())
        if u and u in unis and not ch.universe_id:
            ch.universe_id = unis[u].id
    s.flush()
    comp_rx = [cp.rx for cp in series.COMPETITIONS]
    new = upd = 0
    for it in data["videos"]:
        if it.get("live") in ("upcoming", "live"):
            continue
        cid = it.get("channel_id")
        if cid in known and known[cid].group == "partner" and not any(rx.search(it.get("title") or "") for rx in comp_rx):
            continue  # a partner channel: only its competition videos
        if cid not in known:
            # from a search or someone else's playlist: keep only competition episodes, under a guest channel
            if not any(rx.search(it.get("title") or "") for rx in comp_rx):
                continue
            ch = Channel(id=cid, name=it.get("channel_name") or cid, group="creator", enabled=True)
            s.add(ch); known[cid] = ch; s.flush(); added_ch += 1
        ch = known[cid]
        dur = _dur(it.get("duration"))
        v = s.get(Video, it["id"])
        if v is None:
            v = Video(id=it["id"], channel_id=cid, channel_name=ch.name, title=it.get("title") or "",
                      description=it.get("description"), published=_ts(it.get("published")),
                      kind=classify(it.get("title") or "", ch.group))
            s.add(v); tag_video(s, v, people); new += 1
        else:
            upd += 1
        if dur is not None:
            v.duration_s = dur
            v.is_short = dur <= 180
        if it.get("description") and not v.description:
            v.description = it["description"]
        if it.get("views") is not None:
            v.views = it["views"]
        if it.get("tags"):
            v.tags = it["tags"]
    s.merge(Setting(key="catalogue_pulled", value=data.get("pulled", "")))
    s.flush()
    comps = series.build(s)
    return {"channels_added": added_ch, "videos_added": new, "videos_updated": upd,
            "playlists": len(data.get("playlists", [])), "competitions": comps}
