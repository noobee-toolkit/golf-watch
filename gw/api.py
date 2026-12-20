"""The app server: one small JSON API plus the web app (phone, PC, TV, Flagline, personal OS)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func, or_, select

from . import db, h2h, handicap, stitch
from .classify import KINDS
from .models import (Channel, Grouping, GroupingVideo, Person, Result, ReviewItem, Round, SponsorSegment,
                     Universe, Video, VideoPerson, WatchState)
from .spoilers import mask_title

app = FastAPI(title="Golf Watch")
from . import auth as _auth  # noqa: E402

app.middleware("http")(_auth.middleware)
app.include_router(_auth.router)
WEB = Path(__file__).resolve().parent.parent / "web"


def _thumb(vid: str) -> str:
    return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"


def _video_card(s, v: Video, ws: WatchState | None, spoiler_free: bool) -> dict:
    finished = bool(ws and ws.finished)
    hide = spoiler_free and not finished
    gv = s.scalar(select(GroupingVideo).join(Grouping).where(GroupingVideo.video_id == v.id,
                                                             Grouping.kind.in_(["multipart", "storyline", "event"])))
    group = None
    if gv:
        g = gv.grouping
        group = {"id": g.id, "kind": g.kind, "name": mask_title(g.name) if hide else g.name,
                 "part": gv.position + 1, "of": len(g.items), "label": gv.label}
    return {
        "id": v.id, "title": mask_title(v.title) if hide else v.title, "masked": hide and mask_title(v.title) != v.title,
        "title_raw": v.title, "title_masked": mask_title(v.title),
        "uni": v.channel.universe_id if v.channel else None, "ch_group": v.channel.group if v.channel else None,
        "channel": v.channel_name, "published": v.published.isoformat() if v.published else None,
        "duration_s": v.duration_s, "kind": v.kind, "kind_label": KINDS.get(v.kind, v.kind),
        "thumb": _thumb(v.id), "blur_thumb": hide,
        "progress": (ws.position_s / v.duration_s) if ws and v.duration_s else 0,
        "finished": finished, "group": group,
    }


def _one_part_per_match(cards: list[dict]) -> list[dict]:
    """A multi-part match appears once in the feed: its earliest part you haven't finished."""
    first: dict[int, dict] = {}
    for c in cards:
        g = c["group"]
        if g and g["kind"] == "multipart":
            if g["id"] not in first or g["part"] < first[g["id"]]["group"]["part"]:
                first[g["id"]] = c
    keep = {id(c) for c in first.values()}
    return [c for c in cards if not (c["group"] and c["group"]["kind"] == "multipart") or id(c) in keep]


@app.get("/api/settings")
def get_settings():
    with db.session() as s:
        return {k: db.get_setting(s, k) for k in db.DEFAULT_SETTINGS}


class SettingsIn(BaseModel):
    spoiler_free: bool | None = None
    skip_categories: list[str] | None = None
    just_golf_categories: list[str] | None = None
    hide_shorts: bool | None = None


@app.put("/api/settings")
def put_settings(body: SettingsIn):
    with db.session() as s:
        for k, v in body.model_dump(exclude_none=True).items():
            db.set_setting(s, k, v)
    return get_settings()


class KeyIn(BaseModel):
    key: str


@app.get("/api/admin/youtube-key")
def yt_key_status():
    from . import config
    with db.session() as s:
        k = config.YOUTUBE_API_KEY or db.get_setting(s, "youtube_api_key") or ""
    return {"set": bool(k), "ends": k[-4:] if k else None}


@app.put("/api/admin/youtube-key")
def yt_key_set(body: KeyIn):
    with db.session() as s:
        db.set_setting(s, "youtube_api_key", body.key.strip())
    return yt_key_status()


@app.get("/api/kinds")
def kinds():
    return KINDS


@app.get("/api/universes")
def universes():
    with db.session() as s:
        return [{"id": u.id, "name": u.name, "enabled": u.enabled} for u in s.scalars(select(Universe))]


@app.put("/api/universes/{uid}")
def toggle_universe(uid: int, enabled: bool):
    with db.session() as s:
        u = s.get(Universe, uid)
        if not u:
            raise HTTPException(404)
        u.enabled = enabled
    return {"ok": True}


@app.get("/api/channels")
def channels():
    with db.session() as s:
        counts = dict(s.execute(select(Video.channel_id, func.count()).group_by(Video.channel_id)).all())
        return sorted(({"id": c.id, "name": c.name, "group": c.group, "region": c.region, "enabled": c.enabled,
                        "universe_id": c.universe_id, "videos": counts.get(c.id, 0), "resolved": not c.id.startswith("?")}
                       for c in s.scalars(select(Channel))), key=lambda c: c["name"].lower())


class ChannelIn(BaseModel):
    enabled: bool | None = None
    region: str | None = None
    group: str | None = None
    universe_id: int | None = None


@app.put("/api/channels/{cid}")
def put_channel(cid: str, body: ChannelIn):
    with db.session() as s:
        c = s.get(Channel, cid)
        if not c:
            raise HTTPException(404)
        for k, v in body.model_dump(exclude_unset=True).items():
            setattr(c, k, v if v != "" else None)
    return {"ok": True}


@app.get("/api/feed")
def feed(kind: str | None = None, channel: str | None = None, region: str | None = None, include_watched: bool = False,
         limit: int = 60, offset: int = 0):
    with db.session() as s:
        spoiler_free = db.get_setting(s, "spoiler_free")
        q = (select(Video, WatchState).outerjoin(WatchState, WatchState.video_id == Video.id)
             .outerjoin(Channel, Channel.id == Video.channel_id)
             .outerjoin(Universe, Universe.id == Channel.universe_id)
             .where(or_(Channel.enabled.is_(None), Channel.enabled.is_(True)),
                    or_(Universe.enabled.is_(None), Universe.enabled.is_(True)),
                    or_(WatchState.hidden.is_(None), WatchState.hidden.is_(False))))
        if db.get_setting(s, "hide_shorts"):
            q = q.where(Video.is_short.is_(False))
        if kind:
            q = q.where(Video.kind.in_(kind.split(",")))
        if channel:
            q = q.where(Video.channel_name == channel)
        if region:
            q = q.where(Channel.region == region)
        if not include_watched:
            q = q.where(or_(WatchState.finished.is_(None), WatchState.finished.is_(False)))
        q = q.order_by(Video.published.desc().nulls_last()).limit(limit).offset(offset)
        items = _one_part_per_match([_video_card(s, v, ws, spoiler_free) for v, ws in s.execute(q)])
        cont = [_video_card(s, v, ws, spoiler_free) for v, ws in s.execute(
            select(Video, WatchState).join(WatchState).where(WatchState.finished.is_(False), WatchState.position_s > 30,
                                                            WatchState.hidden.is_(False))
            .order_by(WatchState.updated.desc()).limit(10))]
        return {"continue": cont if offset == 0 else [], "items": items}


@app.get("/api/video/{vid}")
def video(vid: str):
    with db.session() as s:
        v = s.get(Video, vid)
        if not v:
            raise HTTPException(404)
        ws = s.get(WatchState, vid)
        card = _video_card(s, v, ws, db.get_setting(s, "spoiler_free"))
        card["resume_s"] = ws.position_s if ws and not ws.finished else 0
        card["segments"] = [{"category": g.category, "start": g.start, "end": g.end}
                            for g in s.scalars(select(SponsorSegment).where(SponsorSegment.video_id == vid)
                                               .order_by(SponsorSegment.start))]
        card["skip_categories"] = db.get_setting(s, "skip_categories")
        card["just_golf_categories"] = db.get_setting(s, "just_golf_categories")
        from .models import OfflineCopy
        card["offline"] = bool(s.get(OfflineCopy, vid))
        card["people"] = [{"id": vp.person.id, "name": vp.person.name, "side": vp.side} for vp in v.people]
        if card["group"]:
            g = s.get(Grouping, card["group"]["id"])
            card["group"]["items"] = [{"id": i.video_id, "label": i.label, "position": i.position, "channel": i.video.channel_name,
                                       "title": i.video.title if not card["blur_thumb"] else mask_title(i.video.title)} for i in g.items]
        return card


class ProgressIn(BaseModel):
    position_s: float
    finished: bool = False


@app.post("/api/video/{vid}/progress")
def progress(vid: str, body: ProgressIn):
    with db.session() as s:
        ws = s.get(WatchState, vid) or WatchState(video_id=vid)
        ws.position_s, ws.updated = body.position_s, datetime.utcnow()
        ws.finished = ws.finished or body.finished
        s.merge(ws)
    return {"ok": True}


@app.post("/api/video/{vid}/hide")
def hide(vid: str):
    with db.session() as s:
        ws = s.get(WatchState, vid) or WatchState(video_id=vid)
        ws.hidden = True
        s.merge(ws)
    return {"ok": True}


@app.get("/api/people")
def people():
    with db.session() as s:
        counts = dict(s.execute(select(VideoPerson.person_id, func.count()).group_by(VideoPerson.person_id)).all())
        return sorted(({"id": p.id, "name": p.name, "videos": counts.get(p.id, 0)} for p in s.scalars(select(Person))),
                      key=lambda x: -x["videos"])


@app.get("/api/people/{pid}")
def person(pid: int):
    with db.session() as s:
        p = s.get(Person, pid)
        if not p:
            raise HTTPException(404)
        spoiler_free = db.get_setting(s, "spoiler_free")
        names = {x.id: x.name for x in s.scalars(select(Person))}
        recs = h2h.records(s, pid)
        rounds = [handicap.R(r.played or datetime.min, r.holes, r.adjusted_gross, r.course_rating, r.slope, r.pcc)
                  for r in s.scalars(select(Round).where(Round.person_id == pid, Round.confirmed.is_(True)))]
        hc = handicap.handicap_index(rounds)
        return {
            "id": p.id, "name": p.name, "aliases": p.aliases,
            "appearances": h2h.appearances(s, pid),
            "rivalries": [{"opponent": names.get(r["opponent_id"]), "meetings": r["w"] + r["l"] + r["h"],
                           **({"record": None} if spoiler_free else {"record": f'{r["w"]}-{r["l"]}-{r["h"]}'})}
                          for r in sorted(recs, key=lambda r: -(r["w"] + r["l"] + r["h"]))],
            "handicap": hc,
            "spoiler_free": spoiler_free,
        }


@app.get("/api/groupings")
def groupings(kind: str | None = None):
    with db.session() as s:
        q = select(Grouping)
        if kind:
            q = q.where(Grouping.kind == kind)
        return [{"id": g.id, "kind": g.kind, "name": g.name, "official": g.official, "confirmed": g.confirmed,
                 "videos": len(g.items)} for g in s.scalars(q)]


@app.get("/api/groupings/{gid}")
def grouping(gid: int):
    with db.session() as s:
        g = s.get(Grouping, gid)
        if not g:
            raise HTTPException(404)
        spoiler_free = db.get_setting(s, "spoiler_free")
        items = []
        for i in g.items:
            card = _video_card(s, i.video, s.get(WatchState, i.video_id), spoiler_free)
            items.append({"label": i.label, "role": i.role, "video": {"id": card["id"], "title": card["title"], "channel": card["channel"]}})
        return {"id": g.id, "kind": g.kind, "name": g.name, "official": g.official, "confirmed": g.confirmed, "items": items}


@app.get("/api/review")
def review():
    with db.session() as s:
        out = []
        for r in s.scalars(select(ReviewItem).where(ReviewItem.status == "open").order_by(ReviewItem.created)):
            v = s.get(Video, r.video_id) if r.video_id else None
            linked = [s.get(Video, x) for x in (r.proposal or {}).get("videos", [])]
            out.append({"id": r.id, "kind": r.kind, "confidence": r.confidence, "proposal": r.proposal,
                        "videos": [{"id": x.id, "title": x.title, "channel": x.channel_name} for x in linked if x],
                        "video": {"id": v.id, "title": v.title, "channel": v.channel_name} if v else None})
        return out


class ReviewIn(BaseModel):
    action: str  # accept | reject
    name: str | None = None


@app.post("/api/review/{rid}")
def review_action(rid: int, body: ReviewIn):
    with db.session() as s:
        r = s.get(ReviewItem, rid)
        if not r:
            raise HTTPException(404)
        if body.action == "reject":
            r.status = "rejected"
        elif r.kind == "grouping":
            stitch.accept_grouping(s, r, body.name)
        elif r.kind == "result":
            res = s.scalar(select(Result).where(Result.video_id == r.video_id).order_by(Result.id.desc()))
            if res:
                res.confirmed = True
            r.status = "accepted"
        elif r.kind == "players":
            for name in r.proposal.get("new_people", []):
                if not s.scalar(select(Person).where(Person.name == name)):
                    s.add(Person(name=name, aliases=[]))
            r.status = "accepted"
        else:
            r.status = "accepted"
    return {"ok": True}


from .api_more import router as _more  # noqa: E402  (iterations 5-7)

app.include_router(_more)
from .api_explore import router as _explore  # noqa: E402  (redesign)

app.include_router(_explore)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
