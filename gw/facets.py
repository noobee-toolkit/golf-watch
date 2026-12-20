"""Deeper categories, read from titles and descriptions: formats, stakes and twists, series, course types.

Everything here is derived, so it is recomputed rather than stored. Each facet has a key, a label, the group it
belongs to and a test. Results are cached for a few minutes because the library changes slowly.
"""
from __future__ import annotations

import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select

from .models import Channel, Course, Video


@dataclass
class Facet:
    key: str
    label: str
    group: str  # format | stakes | series
    pattern: str
    blurb: str = ""
    kinds: tuple[str, ...] = ()  # also counts videos of these kinds
    family: str | None = None  # Break 50 belongs to the Break-X family
    rx: re.Pattern = field(init=False)

    def __post_init__(self):
        self.rx = re.compile(self.pattern, re.I)


F = [
    # formats: what they're actually playing
    Facet("break_x", "Break-X", "format", r"\b(break|breaking|shoot|beat)\s*(50|60|70|75|80|90|100)\b|\bbreak\s*(par|pebble)\b",
          "Trying to break a number, often from the front tees", kinds=("break_x",)),
    Facet("course_record", "Course record", "format", r"course record|\bbroke .{0,20}record|\bbreak(ing)? .{0,25}record", "Chasing a course record"),
    Facet("stroke", "Stroke play", "format", r"stroke ?play|\bmedal\b|every shot counts|\b18 holes? (of|at)\b", "Every shot counts"),
    Facet("match", "Match play", "format", r"match ?play|\bvs\.?\b|\bv\b(?= [A-Z])|\bversus\b|\bmatch\b(?! made)", "Head to head, hole by hole", kinds=("match",)),
    Facet("scramble", "Scramble", "format", r"scramble", "Pick the best shot, everyone plays from there"),
    Facet("2v2", "2v2", "format", r"\b2\s?v\s?2\b|\b2 ?vs ?2\b|two[- ]man|\bteams?\b.{0,20}\bvs\b|best ball|fourball|four[- ]ball", "Pairs: best ball and fourball"),
    Facet("alt_shot", "Alt shot", "format", r"alt(ernate)?[- ]?shot|foursomes", "Partners take turns with one ball"),
    Facet("skins", "Skins", "format", r"\bskins?\b(?! ?care)", "Win the hole, win the money"),
    # stakes and twists
    Facet("bets", "Bets and forfeits", "stakes", r"\$\d|£\d|\bbet\b|\bwager|loser|forfeit|punishment|shaves?|for \d+k|\bmoney\b|cash", "Something riding on it"),
    Facet("tour_pro", "Tour pros", "stakes", r"\b(pga|lpga|liv|dp world|tour) (pro|player)s?\b|\btour pro\b|\bmajor champion\b|vs (a|the) pro", "A tour player turns up"),
    Facet("hio", "Hole-in-one hunts", "stakes", r"hole[- ]in[- ]one|\bace\b|\baces\b", "Going for an ace"),
    Facet("hcp", "Handicap tests", "stakes", r"handicap|\bscratch\b|\bhcp\b|\d+ handicapper|what is my", "How good are they really"),
    Facet("front_tees", "From the front tees", "stakes", r"front tees?|forward tees|ladies tees|red tees", "Shorter course, lower numbers"),
    Facet("par3", "Par 3 courses", "stakes", r"par[- ]?3 course|par three course|short course|pitch (and|&|n) putt", "Short-course golf"),
    Facet("one_club", "One club", "stakes", r"one club|1 club|only (a|one) (\w+ )?(club|iron|wedge|putter)", "Whole round with one club"),
    Facet("night", "Night golf", "stakes", r"night golf|in the dark|glow ?ball|midnight", "After dark"),
    # series that aren't (yet) groupings
    Facet("break50", "Break 50", "series", r"\bbreak(ing)?\s*50\b|\bshoot\s*(under )?50\b", "Started by Bryson, copied across the channels", family="break_x"),
    Facet("break60", "Break 60", "series", r"\bbreak(ing)?\s*60\b", family="break_x"),
    Facet("break80", "Break 80", "series", r"\bbreak(ing)?\s*80\b", family="break_x"),
    Facet("break100", "Break 100", "series", r"\bbreak(ing)?\s*100\b", family="break_x"),
    Facet("showdown", "The Showdown", "series", r"the showdown", "Finch v Shiels, split across both channels"),
    Facet("50states", "50 States in 50 Days", "series", r"50 states", "Good Good's daily series"),
    Facet("major_cut", "Can We Make Major Cut", "series", r"major cut", "Same challenge, several channels"),
]
BY_KEY = {f.key: f for f in F}
GROUPS = {"format": "Formats", "stakes": "Stakes and twists", "series": "Series"}

# Where to find the original of a copied series, by channel name
ORIGINALS = {"break50": "Bryson DeChambeau"}

# course types for the landscape skin; anything not listed counts as parkland
LINKS = re.compile(r"st\.? andrews|old course|links|carnoustie|birkdale|portrush|troon|turnberry|muirfield|lytham|"
                   r"hoylake|sandwich|kingsbarns|dunes|bandon|barnbougle|lost farms|cabot|machrihanish|prestwick|ballybunion|lahinch", re.I)
DESERT = re.compile(r"scottsdale|vegas|palm springs|desert|arizona|dubai|tpc scottsdale|abu dhabi", re.I)
SHORT = re.compile(r"par 3|short course|cradle|the loop", re.I)


def course_type(name: str) -> str:
    if SHORT.search(name):
        return "short"
    if LINKS.search(name):
        return "links"
    if DESERT.search(name):
        return "desert"
    return "parkland"


_cache: dict = {"t": 0.0}


def index(s) -> dict:
    """{facet key: [video ids]}, plus per-video facet keys. Cached for 5 minutes."""
    if "by_key" in _cache and (_cache.get("frozen") or time.time() - _cache["t"] < 300):
        return _cache
    by_key: dict[str, list[str]] = defaultdict(list)
    by_video: dict[str, list[str]] = defaultdict(list)
    rows = s.execute(select(Video.id, Video.title, Video.description, Video.kind, Video.channel_name, Video.published)
                     .where(Video.is_short.is_(False))).all()
    for vid, title, desc, kind, ch, pub in rows:
        text = title or ""
        lead = (desc or "")[:280]  # the first lines of a description name the format more than the rest
        for f in F:
            hit = f.rx.search(text) or (f.group != "series" and f.key not in ("match",) and f.rx.search(lead))
            if not hit and kind in f.kinds:
                hit = True
            if hit:
                by_key[f.key].append(vid)
                by_video[vid].append(f.key)
    _cache.update(t=time.time(), by_key=dict(by_key), by_video=dict(by_video),
                  meta={vid: (ch, pub) for vid, _t, _d, _k, ch, pub in rows})
    return _cache


def summary(s) -> dict:
    idx = index(s)
    out: dict[str, list] = {g: [] for g in GROUPS}
    for f in F:
        ids = idx["by_key"].get(f.key, [])
        if not ids:
            continue
        chans = Counter(idx["meta"][v][0] for v in ids)
        out[f.group].append({"key": f.key, "label": f.label, "blurb": f.blurb, "videos": len(ids),
                             "channels": len(chans), "family": f.family})
    for g in out:
        out[g].sort(key=lambda x: -x["videos"])
    return out


def courses_summary(s) -> list[dict]:
    rows = s.execute(select(Course.id, Course.name, Course.country, Video.channel_name)
                     .join(Video, Video.course_id == Course.id)).all()
    per: dict[int, dict] = {}
    for cid, name, country, ch in rows:
        d = per.setdefault(cid, {"id": cid, "name": name, "country": country, "videos": 0, "channels": set(),
                                 "type": course_type(name)})
        d["videos"] += 1
        d["channels"].add(ch)
    return sorted(({**d, "channels": len(d["channels"])} for d in per.values()), key=lambda d: -d["videos"])
