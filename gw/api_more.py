"""API for iterations 5-7: courses, products, lessons, tour week, playlists, offline copies."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, select

from . import db, lessons, offline, tour
from .models import (Course, HoleClip, LessonTag, OfflineCopy, Playlist, PlaylistItem, Product, ProductMention,
                     Video, WatchState)

router = APIRouter()


def _cards(s, videos: list[Video]) -> list[dict]:
    from .api import _video_card  # shared card shape
    spoiler_free = db.get_setting(s, "spoiler_free")
    return [_video_card(s, v, s.get(WatchState, v.id), spoiler_free) for v in videos]


# ---------- courses ----------
@router.get("/api/courses")
def courses():
    with db.session() as s:
        counts = dict(s.execute(select(Video.course_id, func.count()).where(Video.course_id.is_not(None))
                                .group_by(Video.course_id)).all())
        out = [{"id": c.id, "name": c.name, "country": c.country, "lat": c.lat, "lon": c.lon,
                "videos": counts.get(c.id, 0)} for c in s.scalars(select(Course))]
        return sorted(out, key=lambda c: (-c["videos"], c["name"]))


@router.get("/api/courses/{cid}")
def course(cid: int):
    with db.session() as s:
        c = s.get(Course, cid)
        if not c:
            raise HTTPException(404)
        vids = list(s.scalars(select(Video).where(Video.course_id == cid).order_by(Video.published.desc())))
        holes = defaultdict(list)
        for hc in s.scalars(select(HoleClip).join(Video).where(Video.course_id == cid)):
            v = s.get(Video, hc.video_id)
            holes[hc.hole].append({"video_id": hc.video_id, "start": hc.start, "end": hc.end, "channel": v.channel_name})
        return {"id": c.id, "name": c.name, "country": c.country, "lat": c.lat, "lon": c.lon,
                "videos": _cards(s, vids), "holes": {h: holes[h] for h in sorted(holes)}}


# ---------- products ----------
@router.get("/api/products")
def products(category: str | None = None):
    with db.session() as s:
        counts = dict(s.execute(select(ProductMention.product_id, func.count()).group_by(ProductMention.product_id)).all())
        q = select(Product)
        if category:
            q = q.where(Product.category == category)
        out = [{"id": p.id, "name": p.name, "brand": p.brand, "category": p.category, "in_my_bag": p.in_my_bag,
                "followed": p.followed, "videos": counts.get(p.id, 0)} for p in s.scalars(q)]
        return sorted(out, key=lambda p: (not p["in_my_bag"], not p["followed"], -p["videos"]))


@router.get("/api/products/{pid}")
def product(pid: int, include_sponsored: bool = True):
    with db.session() as s:
        p = s.get(Product, pid)
        if not p:
            raise HTTPException(404)
        q = select(ProductMention).where(ProductMention.product_id == pid)
        if not include_sponsored:
            q = q.where(ProductMention.sponsored.is_(False))
        ms = list(s.scalars(q))
        vids = {v.id: v for v in s.scalars(select(Video).where(Video.id.in_([m.video_id for m in ms])))}
        ordered = sorted(vids.values(), key=lambda v: v.published or datetime.min, reverse=True)
        cards = _cards(s, ordered)
        sponsored = {m.video_id for m in ms if m.sponsored}
        for c in cards:
            c["sponsored"] = c["id"] in sponsored
        return {"id": p.id, "name": p.name, "brand": p.brand, "category": p.category, "in_my_bag": p.in_my_bag,
                "followed": p.followed, "videos": cards}


@router.put("/api/products/{pid}")
def follow_product(pid: int, followed: bool | None = None, in_my_bag: bool | None = None):
    with db.session() as s:
        p = s.get(Product, pid)
        if not p:
            raise HTTPException(404)
        if followed is not None:
            p.followed = followed
        if in_my_bag is not None:
            p.in_my_bag = in_my_bag
    return {"ok": True}


# ---------- lessons ----------
@router.get("/api/lessons")
def lesson_list(fault: str | None = None, tag: str | None = None, section: str | None = None, text: str | None = None):
    """fault=slice (Flagline swing analyser), tag=skill:putting, or section=putting (Flagline Train section)."""
    with db.session() as s:
        wanted = set(lessons.tags_for(text)) if text else {f"fault:{fault}"} if fault else {tag} if tag else \
            {k for k, v in lessons.TAGS.items() if v[1] == section} if section else set()
        counts = dict(s.execute(select(LessonTag.tag, func.count()).group_by(LessonTag.tag)).all())
        out = {"tags": [{"tag": k, "label": v[0], "section": v[1], "videos": counts.get(k, 0)}
                        for k, v in lessons.TAGS.items()]}
        if wanted:
            vids = list(s.scalars(select(Video).join(LessonTag, LessonTag.video_id == Video.id)
                                  .where(LessonTag.tag.in_(wanted)).distinct().order_by(Video.published.desc()).limit(60)))
            out["videos"] = _cards(s, vids)
        return out


# ---------- tour this week ----------
@router.get("/api/tour/week")
def tour_week(days: int = 7):
    with db.session() as s:
        since = datetime.utcnow() - timedelta(days=days)
        vids = list(s.scalars(select(Video).where(Video.kind == "tour", Video.published >= since)
                              .order_by(Video.published.desc())))
        if not vids:  # nothing this week (or old data): the latest 40 instead
            vids = list(s.scalars(select(Video).where(Video.kind == "tour").order_by(Video.published.desc()).limit(40)))
        cats = defaultdict(list)
        for v, card in zip(vids, _cards(s, vids)):
            key, label = tour.tour_category(v.title)
            card["event"] = tour.event_name(v.title)
            cats[(key, label)].append(card)
        order = [c[0] for c in tour.TOUR_CATS] + ["other"]
        return [{"key": k, "label": l, "videos": cats[(k, l)]} for k, l in sorted(cats, key=lambda kl: order.index(kl[0]))]


# ---------- playlists ----------
class ItemIn(BaseModel):
    video_id: str
    start: float | None = None
    end: float | None = None
    note: str | None = None


@router.get("/api/playlists")
def playlists():
    with db.session() as s:
        return [{"id": p.id, "name": p.name, "kind": p.kind, "items": len(p.items)} for p in s.scalars(select(Playlist))]


@router.post("/api/playlists")
def new_playlist(name: str, kind: str = "range"):
    with db.session() as s:
        p = Playlist(name=name, kind=kind)
        s.add(p)
        s.flush()
        return {"id": p.id}


@router.get("/api/playlists/{pid}")
def playlist(pid: int):
    with db.session() as s:
        p = s.get(Playlist, pid)
        if not p:
            raise HTTPException(404)
        return {"id": p.id, "name": p.name, "kind": p.kind, "items": [
            {"id": i.id, "video_id": i.video_id, "title": i.video.title, "channel": i.video.channel_name,
             "start": i.start, "end": i.end, "note": i.note} for i in p.items]}


@router.post("/api/playlists/{pid}/items")
def add_item(pid: int, body: ItemIn):
    with db.session() as s:
        p = s.get(Playlist, pid)
        if not p or not s.get(Video, body.video_id):
            raise HTTPException(404)
        p.items.append(PlaylistItem(position=len(p.items), **body.model_dump()))
    return {"ok": True}


@router.delete("/api/playlists/{pid}/items/{iid}")
def remove_item(pid: int, iid: int):
    with db.session() as s:
        i = s.get(PlaylistItem, iid)
        if i and i.playlist_id == pid:
            s.delete(i)
    return {"ok": True}


# ---------- offline copies (personal build) ----------
@router.get("/api/offline")
def offline_list():
    with db.session() as s:
        return {"enabled": offline.enabled(),
                "copies": [{"video_id": c.video_id, "bytes": c.bytes} for c in s.scalars(select(OfflineCopy))]}


@router.post("/api/offline/{vid}")
def offline_add(vid: str):
    if not offline.enabled():
        raise HTTPException(400, "Offline copies are off (GW_OFFLINE=on in .env)")
    with db.session() as s:
        c = offline.download(s, vid)
        return {"ok": True, "bytes": c.bytes}


@router.delete("/api/offline/{vid}")
def offline_remove(vid: str):
    with db.session() as s:
        offline.remove(s, vid)
    return {"ok": True}


@router.get("/media/{vid}.mp4")
def media(vid: str):
    with db.session() as s:
        c = s.get(OfflineCopy, vid)
        if not c or not Path(c.path).exists():
            raise HTTPException(404)
        return FileResponse(c.path, media_type="video/mp4")
