"""Endpoints for the redesign: home hero, Explore, formats and series, courses, the connections map, and what a
video is connected to. Every entity comes with its skin so the app can colour each screen by what it shows."""
from __future__ import annotations

import itertools
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select

from . import db, facets, skins
from .classify import KINDS
from .models import (Channel, Course, Grouping, GroupingVideo, HoleClip, Person, Product, ProductMention, Universe,
                     Video, VideoPerson, WatchState)
from .spoilers import mask_title

router = APIRouter()


# ---------- shared helpers ----------

_HP: dict = {}
_PIC: dict = {}


def _pic(name: str) -> str | None:
    """A player's picture (their channel's), cached like _HP."""
    import time as _t
    if _PIC.get("v") is None or not (_PIC.get("frozen") or _t.time() - _PIC["t"] < 60):
        from . import avatars
        with db.session() as s2:
            _PIC["v"] = avatars.person_pictures(s2)
        _PIC["t"] = _t.time()
    return _PIC["v"].get(name)


def _home_people(s) -> dict[str, str]:
    """Channel name -> the player whose channel it is ('Peter Finch Golf' -> 'Peter Finch'). Kept for a minute."""
    import time as _t
    if _HP.get("v") is not None and (_HP.get("frozen") or _t.time() - _HP["t"] < 60):
        return _HP["v"]
    _HP["v"] = out = _home_people_build(s)
    _HP["t"] = _t.time()
    return out


def _home_people_build(s) -> dict[str, str]:
    people = [p.name for p in s.scalars(select(Person))]
    out = {}
    for (ch,) in s.execute(select(Video.channel_name).distinct()):
        low = (ch or "").lower().replace(" ", "")
        for name in people:
            full, last = name.lower().replace(" ", ""), name.split()[-1].lower()
            if full in low or (len(last) > 4 and low.startswith(last)):
                out[ch] = name
                break
    return out


def _people_by_video(s, ids: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    if not ids:
        return out
    for vid, name in s.execute(select(VideoPerson.video_id, Person.name).join(Person).where(VideoPerson.video_id.in_(ids))):
        out[vid].append(name)
    return out


def cards(s, videos: list[Video], hp: dict | None = None) -> list[dict]:
    """Video cards with skin, players and spoiler masking."""
    from .api import _video_card
    hp = hp if hp is not None else _home_people(s)
    sf = db.get_setting(s, "spoiler_free")
    ids = [v.id for v in videos]
    ppl = _people_by_video(s, ids)
    ws = {w.video_id: w for w in s.scalars(select(WatchState).where(WatchState.video_id.in_(ids)))} if ids else {}
    out = []
    for v in videos:
        c = _video_card(s, v, ws.get(v.id), sf)
        c["people"] = ppl.get(v.id, [])
        c["skin"] = skins.for_video(v.channel_name, v.kind, c["people"], hp)
        c["tag"] = " · ".join(n.split()[-1] for n in c["people"][:2]).upper() or (v.channel_name or "").upper()
        out.append(c)
    return out


def _videos(s, ids, order_recent=True, limit=None) -> list[Video]:
    if not ids:
        return []
    q = select(Video).where(Video.id.in_(list(ids)))
    if order_recent:
        q = q.order_by(Video.published.desc().nulls_last())
    if limit:
        q = q.limit(limit)
    return list(s.scalars(q))


def _person_card(name: str, extra: dict | None = None) -> dict:
    return {"name": name, "ini": skins.initials(name), "skin": skins.person(name), "img": _pic(name), **(extra or {})}


def _pair_names(g: Grouping) -> list[str]:
    return [x.strip() for x in g.name.split(" vs ")] if " vs " in g.name else []


# ---------- home ----------

@router.get("/api/home")
def home():
    from .api import feed
    with db.session() as s:
        hp = _home_people(s)
        f = feed(limit=int(__import__('os').environ.get('GW_HOME_LIMIT', '40')))
        ids = [c["id"] for c in f["items"]]
        vids = {v.id: v for v in _videos(s, ids)}
        items = cards(s, [vids[i] for i in ids if i in vids], hp)
        unwatched = {c["id"] for c in items}

        # storylines and who has something new
        stories = []
        for g in s.scalars(select(Grouping).where(Grouping.kind == "storyline")):
            names = _pair_names(g)
            vids_g = [i.video for i in g.items]
            chans = {v.channel_name for v in vids_g}
            fin = {w.video_id for w in s.scalars(select(WatchState).where(WatchState.video_id.in_([v.id for v in vids_g]),
                                                                          WatchState.finished.is_(True)))}
            new = [v for v in vids_g if v.id not in fin]
            last = max((v.published or datetime.min for v in vids_g), default=datetime.min)
            stories.append({"id": g.id, "name": g.name, "people": [_person_card(n) for n in names], "video_ids": [v.id for v in vids_g],
                            "meetings": len(vids_g), "channels": len(chans), "new": len(new), "last": last.isoformat(),
                            "skin": skins.person(names[0]) if names else skins.SERIES})
        stories.sort(key=lambda x: (-x["new"], x["last"]), reverse=False)
        stories.sort(key=lambda x: (x["new"] == 0, -datetime.fromisoformat(x["last"]).timestamp()))

        fav_counts = Counter(n for c in items for n in c["people"])
        people = [p.name for p in s.scalars(select(Person))]
        totals = dict(s.execute(select(Person.name, func.count()).join(VideoPerson).group_by(Person.name)).all())
        favs = sorted(people, key=lambda n: (-fav_counts.get(n, 0), -totals.get(n, 0)))[:10]
        pid = {p.name: p.id for p in s.scalars(select(Person))}
        faves = [_person_card(n, {"id": pid[n], "new": fav_counts.get(n, 0)}) for n in favs]

        # hero: new storyline parts first, then unwatched multi-part/event videos, then the newest long video
        hero = []
        for st in [x for x in stories if x["new"]][:2]:
            g = s.get(Grouping, st["id"])
            fin = {w.video_id for w in s.scalars(select(WatchState).where(WatchState.finished.is_(True)))}
            v = next(i.video for i in sorted(g.items, key=lambda i: -(i.video.published or datetime.min).timestamp())
                     if i.video.id not in fin)
            c = cards(s, [v], hp)[0]
            c["badge"], c["kind_line"] = "NEW IN YOUR STORYLINE", st["name"]
            c["big"] = " vs ".join(n.split()[-1] for n in _pair_names(g)).upper() or c["title"]
            c["mark"] = "\n".join(skins.initials(n) for n in _pair_names(g))
            c["faces"] = [{"img": _pic(n), "skin": skins.person(n), "ini": skins.initials(n)} for n in _pair_names(g)]
            c["skin"] = c["skin"]
            hero.append(c)
        creator = [c for c in items if c["kind"] not in ("tour", "lesson", "gear", "podcast", "other") and c.get("ch_group") in (None, "creator")]
        def rank(c):
            return (-(len(c["people"]) >= 2), -(c["kind"] in ("event_episode", "multipart")), -(c["kind"] == "break_x"),
                    -(c["kind"] == "match"), -(bool(c["people"])))
        for c in sorted(creator, key=rank):
            if len(hero) >= 4:
                break
            if c["id"] in {h["id"] for h in hero}:
                continue
            h = dict(c)
            h["badge"] = {"event_episode": "EVENT · UNWATCHED", "multipart": "MULTI-PART MATCH", "break_x": "BREAK-X",
                          "match": "NEW MATCH"}.get(c["kind"], "NEW")
            h["kind_line"] = c["kind_label"]
            h["big"] = " vs ".join(n.split()[-1] for n in c["people"][:2]).upper() if len(c["people"]) > 1 else ""
            h["mark"] = "\n".join(skins.initials(n) for n in c["people"][:2]) or skins.initials(c["channel"])
            h["faces"] = [{"img": _pic(n), "skin": skins.person(n), "ini": skins.initials(n)} for n in c["people"][:2]]
            hero.append(h)
        return {"hero": hero, "faves": faves, "storylines": stories[:8], "items": items, "continue": cards(
            s, _videos(s, [c["id"] for c in f["continue"]]), hp), "spoiler_free": db.get_setting(s, "spoiler_free")}


# ---------- explore ----------

@router.get("/api/explore")
def explore():
    with db.session() as s:
        sm = facets.summary(s)
        for x in sm["format"]:
            x["skin"] = skins.FORMAT
        for x in sm["stakes"]:
            x["skin"] = skins.STAKES
        series = []
        for x in sm["series"]:
            series.append({**x, "type": "format" if x.get("family") else "series", "href": f"#/facet/{x['key']}",
                           "skin": skins.FORMAT if x.get("family") else skins.SERIES, "ab": x["label"][:3].upper()})
        for u in s.scalars(select(Universe)):
            n = s.scalar(select(func.count()).select_from(Video).join(Channel).where(Channel.universe_id == u.id)) or 0
            series.append({"key": f"u{u.id}", "label": u.name, "videos": n, "type": "universe", "href": f"#/universe/{u.id}",
                           "skin": skins.universe(u.name), "ab": "".join(w[0] for w in u.name.split() if w[0].isalnum())[:3].upper(),
                           "blurb": "Universe" + ("" if u.enabled else " · switched off")})
        for g in s.scalars(select(Grouping).where(Grouping.kind == "competition")):
            c = _comp_summary(s, g)
            if c["episodes"]:
                series.append({"key": f"c{g.id}", "label": g.name, "videos": c["episodes"], "type": "competition",
                               "href": f"#/competition/{g.id}", "skin": c["skin"], "ab": c["ab"],
                               "blurb": f"{c['seasons']} season{'s' if c['seasons'] != 1 else ''} · {c['episodes']} episodes · {len(c['channels'])} channels"})
        for g in s.scalars(select(Grouping).where(Grouping.kind == "storyline")):
            names = _pair_names(g)
            series.append({"key": f"g{g.id}", "label": g.name, "videos": len(g.items), "type": "found",
                           "href": f"#/group/{g.id}", "skin": skins.person(names[0]) if names else skins.SERIES,
                           "ab": "-".join(skins.initials(n)[0] for n in names) or "S",
                           "faces": [{"img": _pic(n), "skin": skins.person(n), "ini": skins.initials(n)} for n in names],
                           "blurb": f"{len(g.items)} shared videos · {len({i.video.channel_name for i in g.items})} channels"})
        series.sort(key=lambda x: (["competition", "universe", "format", "series", "found"].index(x["type"]), -x["videos"]))
        courses = facets.courses_summary(s)
        for c in courses:
            c["skin"] = skins.COURSES[c["type"]]
        kinds = dict(s.execute(select(Video.kind, func.count()).group_by(Video.kind)).all())
        uk = s.scalar(select(func.count()).select_from(Video).join(Channel).where(Channel.region == "UK")) or 0
        beyond = [{"key": k, "label": l, "videos": kinds.get(k, 0), "href": h, "skin": skins.KINDS.get(k, skins.BRAND)}
                  for k, l, h in [("tour", "Tour", "#/tour"), ("lesson", "Lessons", "#/lessons"), ("gear", "Gear", "#/gear"),
                                  ("course_vlog", "Course vlogs", "#/feed/course_vlog"), ("podcast", "Podcasts", "#/feed/podcast")]]
        beyond.append({"key": "uk", "label": "UK creators", "videos": uk, "href": "#/feed/uk", "skin": skins.person("Peter Finch")})
        return {"formats": sm["format"], "stakes": sm["stakes"], "series": series, "courses": courses[:24], "beyond": beyond}


@router.get("/api/facet/{key}")
def facet(key: str, limit: int = 120):
    f = facets.BY_KEY.get(key)
    if not f:
        raise HTTPException(404)
    with db.session() as s:
        idx = facets.index(s)
        ids = idx["by_key"].get(key, [])
        vids = _videos(s, ids)
        chans = Counter(v.channel_name for v in vids)
        hp = _home_people(s)
        sk = skins.FORMAT if f.group == "format" or f.family else skins.STAKES if f.group == "stakes" else skins.SERIES
        out = {"key": key, "label": f.label, "group": f.group, "blurb": f.blurb, "videos": len(vids), "channels": len(chans),
               "skin": sk, "by_channel": [{"channel": c, "videos": n, "skin": skins.for_video(c, "", [], hp)} for c, n in chans.most_common()],
               "items": cards(s, vids[:limit], hp)}
        orig = facets.ORIGINALS.get(key)
        if orig:
            mine = [v for v in vids if orig.split()[-1].lower() in (v.channel_name or "").lower()]
            out["original"] = {"name": orig, "videos": len(mine), "skin": skins.person(orig), "ini": skins.initials(orig), "img": _pic(orig)}
            out["by_channel"] = [c for c in out["by_channel"] if orig.split()[-1].lower() not in c["channel"].lower()]
        if f.family or key == "break_x":
            fam = f.family or key
            out["family"] = [{"key": x.key, "label": x.label.replace("Break ", ""), "videos": len(idx["by_key"].get(x.key, [])),
                              "channels": len({v[0] for v in (idx["meta"][i] for i in idx["by_key"].get(x.key, []))}),
                              "on": x.key == key}
                             for x in facets.F if x.family == fam]
        return out


# ---------- universes ----------

@router.get("/api/universe/{uid}")
def universe(uid: int):
    with db.session() as s:
        u = s.get(Universe, uid)
        if not u:
            raise HTTPException(404)
        chans = list(s.scalars(select(Channel).where(Channel.universe_id == uid)))
        vids = list(s.scalars(select(Video).where(Video.channel_id.in_([c.id for c in chans]), Video.is_short.is_(False))
                              .order_by(Video.published.desc().nulls_last()).limit(80)))
        hp = _home_people(s)
        finales = [v for v in vids if "final" in v.title.lower()]
        comps = [_comp_summary(s, g) for g in s.scalars(select(Grouping).where(Grouping.kind == "competition", Grouping.universe_id == uid))]
        return {"id": u.id, "name": u.name, "enabled": u.enabled, "skin": skins.universe(u.name),
                "competitions": [c for c in comps if c["episodes"]], "channels": [c.name for c in chans], "finales": cards(s, finales[:6], hp), "items": cards(s, vids, hp)}


# ---------- courses ----------

@router.get("/api/course/{cid}")
def course(cid: int):
    with db.session() as s:
        c = s.get(Course, cid)
        if not c:
            raise HTTPException(404)
        hp = _home_people(s)
        vids = list(s.scalars(select(Video).where(Video.course_id == cid).order_by(Video.published.desc().nulls_last())))
        typ = facets.course_type(c.name)
        by_kind = Counter(v.kind for v in vids)
        chans = Counter(v.channel_name for v in vids)
        clips = list(s.scalars(select(HoleClip).where(or_(HoleClip.course_id == cid, HoleClip.video_id.in_([v.id for v in vids])))))
        holes: dict[int, list] = defaultdict(list)
        vmap = {v.id: v for v in vids}
        for k in clips:
            v = vmap.get(k.video_id) or s.get(Video, k.video_id)
            holes[k.hole].append({"video_id": k.video_id, "start": k.start, "end": k.end,
                                  "channel": v.channel_name if v else "", "title": v.title if v else ""})
        rounds = [v for v in vids if v.kind in ("match", "break_x", "multipart", "event_episode") or (v.duration_s or 0) > 1500]
        idx = facets.index(s)
        shared = Counter(k for v in vids for k in idx["by_video"].get(v.id, []) if facets.BY_KEY[k].group == "series")
        links = [{"key": k, "label": facets.BY_KEY[k].label, "videos": n} for k, n in shared.most_common(3) if n > 1]
        similar = [x for x in facets.courses_summary(s) if x["type"] == typ and x["id"] != cid][:6]
        return {"id": c.id, "name": c.name, "country": c.country, "lat": c.lat, "lon": c.lon, "type": typ,
                "skin": skins.COURSES[typ], "videos": len(vids), "channels": len(chans),
                "counts": {"rounds": len(rounds), "vlogs": by_kind.get("course_vlog", 0), "tour": by_kind.get("tour", 0)},
                "holes": {str(h): sorted(v, key=lambda x: x["channel"]) for h, v in holes.items()},
                "rounds": cards(s, rounds[:24], hp), "all": cards(s, vids[:80], hp), "links": links, "similar": similar,
                "top_channel": chans.most_common(1)[0] if chans else None}


# ---------- connections ----------

def _pairs(s):
    rows = s.execute(select(VideoPerson.video_id, Person.name).join(Person)).all()
    by_vid: dict[str, set] = defaultdict(set)
    for vid, name in rows:
        by_vid[vid].add(name)
    pairs: Counter = Counter()
    for names in by_vid.values():
        for a, b in itertools.combinations(sorted(names), 2):
            pairs[(a, b)] += 1
    return pairs, by_vid


@router.get("/api/map")
def connections():
    with db.session() as s:
        pairs, by_vid = _pairs(s)
        totals = Counter(n for names in by_vid.values() for n in names)
        pid = {p.name: p.id for p in s.scalars(select(Person))}
        nodes = [{"id": pid.get(n), **_person_card(n), "videos": totals[n],
                  "degree": sum(c for (a, b), c in pairs.items() if n in (a, b))} for n in totals]
        edges = [{"a": a, "b": b, "n": c} for (a, b), c in pairs.most_common()]
        groups = {tuple(sorted(_pair_names(g))): g.id for g in s.scalars(select(Grouping).where(Grouping.kind == "storyline"))}
        for e in edges:
            e["group"] = groups.get((e["a"], e["b"]))
        return {"nodes": sorted(nodes, key=lambda x: -x["degree"]), "edges": edges}


@router.get("/api/video/{vid}/connected")
def connected(vid: str):
    with db.session() as s:
        v = s.get(Video, vid)
        if not v:
            raise HTTPException(404)
        out = []
        gv = list(s.scalars(select(GroupingVideo).where(GroupingVideo.video_id == vid)))
        nxt = None
        for x in gv:
            g = x.grouping
            if g.kind == "season":
                top = s.get(Grouping, g.parent_id)
                mains = [i for i in g.items if i.role == "part_of"]
                me = next((i for i in g.items if i.video_id == vid), None)
                if x.role in ("part_of", "also_on"):
                    after = [i for i in mains if i.position > me.position]
                    if after:
                        nxt = {"id": after[0].video_id, "label": after[0].label, "competition": top.name}
                    out.append({"k": "COMPETITION", "v": top.name, "sub": f"{g.name.split(' · ')[0]} · {x.label}" + (" · alt upload" if x.role == "also_on" else ""),
                                "href": f"#/competition/{top.id}?s={g.id}", "skin": _comp_skin(top, s)})
                else:
                    out.append({"k": "COMPETITION", "v": top.name, "sub": "behind the scenes and reactions",
                                "href": f"#/competition/{top.id}?s={g.id}", "skin": _comp_skin(top, s)})
                continue
            if g.kind == "competition":
                continue
            if g.kind == "storyline":
                out.append({"k": "RIVALRY", "v": g.name.replace(" vs ", " · "), "sub": f"{len(g.items)} shared videos",
                            "href": f"#/group/{g.id}", "skin": skins.person(_pair_names(g)[0]) if _pair_names(g) else skins.SERIES})
            else:
                out.append({"k": "PARTS", "v": f"Part {x.position + 1} of {len(g.items)}", "sub": "this match",
                            "href": f"#/group/{g.id}", "skin": skins.SERIES})
        idx = facets.index(s)
        for key in idx["by_video"].get(vid, []):
            f = facets.BY_KEY[key]
            n = len(idx["by_key"].get(key, []))
            k = {"format": "FORMAT", "stakes": "STAKES", "series": "SERIES"}[f.group]
            sk = skins.FORMAT if f.group == "format" or f.family else skins.STAKES if f.group == "stakes" else skins.SERIES
            out.append({"k": k, "v": f.label, "sub": f"{n - 1} more like it" if n > 1 else "only one so far",
                        "href": f"#/facet/{key}", "skin": sk})
        if v.course_id:
            c = s.get(Course, v.course_id)
            n = s.scalar(select(func.count()).select_from(Video).where(Video.course_id == c.id))
            out.append({"k": "COURSE", "v": c.name, "sub": f"{n} videos here", "href": f"#/course/{c.id}",
                        "skin": skins.COURSES[facets.course_type(c.name)]})
        prods = list(s.execute(select(Product.id, Product.name, Product.category).join(ProductMention)
                               .where(ProductMention.video_id == vid, Product.category != "brand").distinct()))
        for p in prods[:3]:
            out.append({"k": "GEAR SEEN", "v": p.name, "sub": p.category or "", "href": f"#/product/{p.id}", "skin": skins.KINDS["gear"]})
        ppl = [vp.person for vp in v.people]
        for p in ppl[:4]:
            out.append({"k": "PLAYER", "v": p.name, "sub": "all their videos", "href": f"#/person/{p.id}", "skin": skins.person(p.name),
                        "ini": skins.initials(p.name), "img": _pic(p.name)})
        order = ["COMPETITION", "PARTS", "SERIES", "RIVALRY", "FORMAT", "STAKES", "COURSE", "GEAR SEEN", "PLAYER"]
        out.sort(key=lambda x: order.index(x["k"]))
        hp = _home_people(s)
        return {"skin": skins.for_video(v.channel_name, v.kind, [p.name for p in ppl], hp), "items": out, "next": nxt}


# ---------- players ----------

@router.get("/api/player/{pid}")
def player(pid: int):
    from .api import person as base
    with db.session() as s:
        p = s.get(Person, pid)
        if not p:
            raise HTTPException(404)
        info = base(pid)
        hp = _home_people(s)
        ids = [x for (x,) in s.execute(select(VideoPerson.video_id).where(VideoPerson.person_id == pid))]
        vids = _videos(s, ids)
        pairs, _ = _pairs(s)
        rivals = sorted(((b if a == p.name else a, n) for (a, b), n in pairs.items() if p.name in (a, b)), key=lambda x: -x[1])
        pidmap = {x.name: x.id for x in s.scalars(select(Person))}
        groups = {tuple(sorted(_pair_names(g))): g.id for g in s.scalars(select(Grouping).where(Grouping.kind == "storyline"))}
        idx = facets.index(s)
        fmts = Counter(k for v in ids for k in idx["by_video"].get(v, []) if facets.BY_KEY[k].group in ("format", "stakes"))
        return {**info, "skin": skins.person(p.name), "ini": skins.initials(p.name), "img": _pic(p.name), "videos": len(ids),
                "channels": len(info["appearances"]),
                "rivals": [{**_person_card(n, {"id": pidmap.get(n), "meetings": c,
                                               "group": groups.get(tuple(sorted((p.name, n))))})} for n, c in rivals[:8]],
                "plays": [{"key": k, "label": facets.BY_KEY[k].label, "videos": n} for k, n in fmts.most_common(6)],
                "latest": cards(s, vids[:24], hp)}


@router.get("/api/story/{gid}")
def story(gid: int):
    with db.session() as s:
        g = s.get(Grouping, gid)
        if not g:
            raise HTTPException(404)
        hp = _home_people(s)
        names = _pair_names(g)
        items = sorted(g.items, key=lambda i: (i.video.published or datetime.min))
        cs = cards(s, [i.video for i in items], hp)
        pidmap = {x.name: x.id for x in s.scalars(select(Person))}
        chans = {c["channel"] for c in cs}
        # official series inside the storyline (e.g. The Showdown) vs the rest
        idx = facets.index(s)
        series_hits = Counter(k for c in cs for k in idx["by_video"].get(c["id"], []) if facets.BY_KEY[k].group == "series")
        main = series_hits.most_common(1)[0][0] if series_hits else None
        inside = [c for c in cs if main and main in idx["by_video"].get(c["id"], [])]
        rest = [c for c in cs if c not in inside]
        return {"id": g.id, "name": g.name, "kind": g.kind, "official": g.official, "confirmed": g.confirmed,
                "people": [_person_card(n, {"id": pidmap.get(n)}) for n in names], "meetings": len(cs), "channels": len(chans),
                "skins": [skins.person(n) for n in names] or [skins.SERIES],
                "series": {"key": main, "label": facets.BY_KEY[main].label, "items": inside} if main else None,
                "rest": rest, "unwatched": sum(1 for c in cs if not c["finished"])}


@router.get("/api/feed2")
def feed2(kind: str | None = None, region: str | None = None, limit: int = 60):
    from .api import feed
    with db.session() as s:
        f = feed(kind=kind, region=region, limit=limit, include_watched=True)
        ids = [c["id"] for c in f["items"]]
        vm = {v.id: v for v in _videos(s, ids)}
        return {"items": cards(s, [vm[i] for i in ids if i in vm])}


# ---------- competitions: seasons -> events -> episodes, from every channel ----------

def _comp_skin(g: Grouping, s) -> dict:
    if g.universe_id:
        u = s.get(Universe, g.universe_id)
        if u:
            return skins.universe(u.name)
    return skins.SERIES


def _comp_summary(s, g: Grouping) -> dict:
    from . import series
    seasons = list(s.scalars(select(Grouping).where(Grouping.parent_id == g.id).order_by(Grouping.id)))
    eps = [i for sg in seasons for i in sg.items if i.role == "part_of"]
    extras = sum(1 for sg in seasons for i in sg.items if i.role == "related_to")
    chans = {i.video.channel_name for sg in seasons for i in sg.items if i.role in ("part_of", "also_on")}
    comp = next((c for c in series.COMPETITIONS if c.name == g.name), None)
    latest = max((i.video.published for i in eps if i.video.published), default=None)
    ids = [i.video_id for i in eps]
    done = set(s.scalars(select(WatchState.video_id).where(WatchState.video_id.in_(ids), WatchState.finished.is_(True)))) if ids else set()
    return {"episode_ids": ids, "new": sum(1 for i in ids if i not in done), "last_season": seasons[-1].name if seasons else "",
            "id": g.id, "name": g.name, "blurb": comp.blurb if comp else "", "seasons": len(seasons), "episodes": len(eps),
            "extras": extras, "channels": sorted(chans), "skin": _comp_skin(g, s), "universe_id": g.universe_id,
            "latest": latest.isoformat() if latest else None,
            "ab": "".join(w[0] for w in re.sub(r"\(.*?\)", "", g.name).split() if w[0].isalnum())[:3].upper()}


@router.get("/api/competitions")
def competitions():
    with db.session() as s:
        out = [_comp_summary(s, g) for g in s.scalars(select(Grouping).where(Grouping.kind == "competition"))]
        out = [c for c in out if c["episodes"]]
        out.sort(key=lambda c: c["latest"] or "", reverse=True)
        return out


@router.get("/api/competition/{gid}")
def competition(gid: int):
    with db.session() as s:
        g = s.get(Grouping, gid)
        if not g or g.kind != "competition":
            raise HTTPException(404)
        hp = _home_people(s)
        head = _comp_summary(s, g)
        seasons = []
        for sg in s.scalars(select(Grouping).where(Grouping.parent_id == g.id).order_by(Grouping.id)):
            mains = [i for i in sg.items if i.role == "part_of"]
            alts = defaultdict(list)
            for i in sg.items:
                if i.role == "also_on":
                    alts[i.position].append({"id": i.video_id, "channel": i.video.channel_name})
            mc = {c["id"]: c for c in cards(s, [i.video for i in mains], hp)}
            events: dict[str, list] = {}
            for i in mains:
                ev, _, ep = (i.label or "").rpartition(" · ")
                events.setdefault(ev, []).append({"label": ep or i.label, "card": mc[i.video_id], "also_on": alts.get(i.position, [])})
            ev_list = []
            for name, rows in events.items():
                nums = sorted(int(m.group(1)) for r in rows if (m := re.match(r"Episode (\d+)", r["label"])))
                missing = [f"Episode {n}" for n in range(1, (nums[-1] if nums else 0) + 1) if n not in nums]
                ev_list.append({"name": name, "episodes": rows, "missing": missing})
            ex = [i.video for i in sg.items if i.role == "related_to"]
            ex.sort(key=lambda v: v.published or datetime.min, reverse=True)
            seasons.append({"id": sg.id, "name": sg.name, "events": ev_list, "extras": cards(s, ex[:60], hp),
                            "episodes": len(mains)})
        return {**head, "season_list": seasons}


# ---------- discovery and collections ----------

@router.get("/api/suggested")
def suggested():
    from . import discovery
    with db.session() as s:
        hp = _home_people(s)
        out = []
        for c in discovery.suggested_channels(s):
            out.append({"id": c["id"], "name": c["name"], "reason": c["reason"], "items": cards(s, c["videos"], hp)})
        handles = [x for x in (db.get_setting(s, "suggested_handles") or []) if not x.get("strong")][:20]
        return {"channels": out, "watching": handles}


def _facet_sample(s, key: str, n: int = 6) -> list[str]:
    """Most-viewed long videos in a facet, for artwork."""
    try:
        ids = facets.index(s)["by_key"].get(key, [])
    except Exception:
        return []
    vs = _videos(s, list(ids))
    vs = [v for v in vs if not v.is_short]
    vs.sort(key=lambda v: -(v.views or 0))
    return [v.id for v in vs[:n]]


@router.get("/api/collections")
def collections():
    """Formats and series big enough to be their own place: 20+ videos across 5+ channels."""
    with db.session() as s:
        sm = facets.summary(s)
        out = []
        for grp in ("series", "format"):
            for x in sm[grp]:
                # challenges people copy (Break 50 and its family, named series), not plain formats like match play
                if (grp == "series" or x.get("family")) and x["videos"] >= 20 and x["channels"] >= 5:
                    out.append({**x, "skin": skins.FORMAT if grp == "format" or x.get("family") else skins.SERIES,
                                "href": f"#/facet/{x['key']}", "ab": x["label"][:3].upper(),
                                "ids": _facet_sample(s, x["key"])})
        out.sort(key=lambda x: -x["videos"])
        return out
