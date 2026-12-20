"""Competitions: seasons -> events -> numbered episodes, gathered from every channel that posts them.

A competition's episodes are often split across several channels (Internet Invitational: Bob Does Sports,
Fore Play and its own channel; YGT: Grant Horvat, Bryan Bros and YGT). Each real episode becomes one entry,
with the other uploads kept as "also on". Vlogs, reactions and podcasts about it are kept as extras.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import Channel, Grouping, GroupingVideo, Universe, Video

EP_RX = re.compile(r"\b(?:episode|ep\.?|e)\s*#?\s*(\d{1,2})\b|\((?:part|pt\.?)\s*(\d{1,2})\)|\b(?:part|pt\.?)\s*(\d{1,2})\b", re.I)
FINALE_RX = re.compile(r"\b(finale|final round|championship round|final day)\b", re.I)
EXTRA_RX = re.compile(r"\b(react|reaction|reacting|podcast|pod\b|recap|review|breakdown|behind the scenes|bts|vlog|"
                      r"press conference|interview|draft|predictions?|preview|announce|trailer|highlights?|"
                      r"rumou?rs?|drama|controvers|explained|what really happened|every shot|in \d+ min|everything you missed|"
                      r"just the golf|cut to|debrief|through my eyes|funniest|fails|top \d+|how .{0,20}works|full details|"
                      r"we missed|wrap[- ]?up|thoughts on|tryout|confirmed|leaks?|secrets|worried|future of|my journey|"
                      r"what if we|we challenged|can i beat|bonus match|prep\b)", re.I)
FAR = datetime(2100, 1, 1)
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


@dataclass
class Competition:
    key: str
    name: str
    match: str
    universe: str | None = None
    blurb: str = ""
    official_channels: tuple[str, ...] = ()  # channel names (lower) that post the real episodes
    season_by_year: bool = True
    first_year: int | None = None
    events: dict[str, str] = field(default_factory=dict)  # regex -> event name
    numbered: bool = False  # real episodes always carry a number (or say Finale)
    cluster_events: bool = False  # events = bursts of releases (YGT stops)
    each_is_event: bool = False  # every episode is its own event (Bob Does Sports Majors)
    event_rx: str | None = r"\bevent\s*#?\s*(\d)\b"
    rx: re.Pattern = field(init=False)

    def __post_init__(self):
        self.rx = re.compile(self.match, re.I)


COMPETITIONS = [
    Competition("internet_invitational", "Internet Invitational", r"internet invitational", "Internet Invitational",
                "Barstool and Bob Does Sports' big-money creator tournament at Big Cedar Lodge. Episodes alternate "
                "between Bob Does Sports, Fore Play and the official channel.",
                ("internetinvitational", "internet invitational", "bobdoessports", "bob does sports", "foreplaygolf",
                 "fore play golf", "foreplaypod", "barstoolsports", "barstool sports"), first_year=2025, event_rx=None, numbered=True),
    Competition("ygt", "YGT (Your Golf Tour)", r"\bygt\b|your golf tour", "YGT (Your Golf Tour)",
                "Grant Horvat and the Bryan Bros' 16-player creator tour: team events, then a $1m finale at Wynn "
                "Las Vegas. Episodes are split across Grant Horvat, Bryan Bros and the YGT channel.",
                ("yourgolftour", "your golf tour", "ygt", "granthorvatgolfs", "grant horvat golf", "bryanbrosgolf",
                 "bryan bros golf", "braddalkegolf", "brad dalke golf"), first_year=2026,
                events={r"pursell": "Pursell Farms", r"rams hill": "Rams Hill", r"wynn|las vegas|vegas": "Wynn Las Vegas finale"},
                cluster_events=True),
    Competition("creator_classic", "Creator Classic", r"creator classic", None,
                "The PGA Tour's creator event at TPC Sawgrass and East Lake.", ("pgatour", "pga tour"), event_rx=None),
    Competition("uk_creator_major", "UK Creator Major", r"uk creator major|creator major", None,
                "UK creators' own major.", (), event_rx=None),
    Competition("two_man", "Two-Man YouTube Golf Tournament", r"two[- ]man youtube golf tournament|2[- ]man youtube golf tournament",
                None, "Pairs from across YouTube golf in one tournament.", (), event_rx=None),
    Competition("good_good_major", "Good Good Majors", r"good good (major|invitational|championship|desert classic)|"
                r"\b(the )?good good (open|masters)\b", None, "Good Good's own majors with the full crew.",
                ("goodgood", "good good"), event_rx=None),
    Competition("bds_majors", "Bob Does Sports Majors", r"bob does sports (major|invitational|open|classic|cup)|"
                r"bob does sports x .* major", "Bob Does Sports", "Robby's own majors with the BDS crew, often at the real "
                "major venue.", ("bobdoessports",), event_rx=None, each_is_event=True),
]
BY_KEY = {c.key: c for c in COMPETITIONS}


def _ep(title: str) -> int | None:
    m = EP_RX.search(title)
    if m:
        return int(next(g for g in m.groups() if g))
    m = re.search(r"\b(?:episode|part)\s+(one|two|three|four|five|six)\b", title, re.I)
    return NUM_WORDS[m.group(1).lower()] if m else None


def _event(c: Competition, title: str) -> str | None:
    for rx, name in c.events.items():
        if re.search(rx, title, re.I):
            return name
    if c.event_rx:
        m = re.search(c.event_rx, title, re.I)
        if m:
            return f"Event {m.group(1)}"
    return None


def classify(c: Competition, v: Video) -> dict | None:
    text = v.title
    in_title = bool(c.rx.search(text))
    in_desc = bool(c.rx.search((v.description or "")[:400]))
    if not in_title and not in_desc:
        return None
    official = (v.channel_name or "").lower().replace(" ", "") in {x.replace(" ", "") for x in c.official_channels}
    if not in_title and not official:
        return None  # only mentioned in someone else's description
    long = (v.duration_s or 0) >= 1200 or v.duration_s is None
    ep = _ep(text)
    finale = bool(FINALE_RX.search(text))
    year = v.published.year if v.published else None
    season = (year - c.first_year + 1) if (year and c.first_year and c.season_by_year) else None
    if EXTRA_RX.search(text):
        role = "extra"
    elif c.official_channels:
        role = "episode" if official and long and (ep or finale or not c.numbered) else "extra"
    else:
        role = "episode" if ep else "extra"
    return {"role": role, "episode": ep, "event": _event(c, text), "season": season, "year": year,
            "finale": finale, "official": official}


def _learn_producers(c: Competition, vids: list) -> None:
    """A channel that posts 2+ numbered episodes of a competition (not recaps) becomes one of its producers."""
    n = Counter()
    for v in vids:
        if c.rx.search(v.title) and _ep(v.title) and not EXTRA_RX.search(v.title) and (v.duration_s or 0) >= 1200:
            n[(v.channel_name or "").lower().replace(" ", "")] += 1
    extra = tuple(ch for ch, k in n.items() if k >= 2 and ch not in c.official_channels)
    if extra:
        c.official_channels = tuple(c.official_channels) + extra


def _cluster_events(rows: list, gap_days: int = 21) -> None:
    """YGT-style stops: releases come in bursts. Name each burst after an explicit event in it, else Event N."""
    eps = sorted([r for r in rows if r[1]["role"] == "episode"], key=lambda r: r[0].published or FAR)
    clusters, cur, last = [], [], None
    for v, h in eps:
        if last and v.published and (v.published - last).days > gap_days:
            clusters.append(cur); cur = []
        cur.append((v, h)); last = v.published or last
    if cur:
        clusters.append(cur)
    for i, cl in enumerate(clusters, 1):
        named = next((h["event"] for _, h in cl if h["event"]), None) or f"Event {i}"
        for _, h in cl:
            h["event"] = named


def build(s: Session) -> dict:
    """Rebuild every competition's seasons, events and episodes. Safe to run hourly."""
    stats = {}
    vids = list(s.scalars(select(Video).where(Video.is_short.is_(False))))
    unis = {u.name: u for u in s.scalars(select(Universe))}
    # clear our own groupings first
    old = list(s.scalars(select(Grouping.id).where(Grouping.kind.in_(("competition", "season", "event_group")))))
    if old:
        s.execute(delete(GroupingVideo).where(GroupingVideo.grouping_id.in_(old)))
        s.execute(delete(Grouping).where(Grouping.id.in_(old)))
        s.flush()
    for c in COMPETITIONS:
        _learn_producers(c, vids)
        hits = [(v, h) for v in vids if (h := classify(c, v))]
        if not hits:
            continue
        uni = unis.get(c.universe) if c.universe else None
        top = Grouping(kind="competition", name=c.name, official=True, confirmed=True, universe_id=uni.id if uni else None)
        s.add(top); s.flush()
        by_season: dict = defaultdict(list)
        for v, h in hits:
            by_season[h["season"] or h["year"] or 0].append((v, h))
        n_eps = 0
        for season in sorted(by_season):
            rows = by_season[season]
            label = (f"Season {season}" if c.first_year and season and season < 100 else str(season or "Earlier"))
            yr = rows[0][1]["year"]
            sg = Grouping(kind="season", name=f"{label} · {yr}" if yr and "Season" in label else label,
                          official=True, confirmed=True, parent_id=top.id, universe_id=top.universe_id)
            s.add(sg); s.flush()
            if c.cluster_events:
                _cluster_events(rows)
            # unnumbered episodes get numbers in release order within their event
            by_ev: dict = defaultdict(list)
            for v, h in rows:
                if h["role"] == "episode":
                    by_ev[h["event"] or ""].append((v, h))
            for evrows in by_ev.values():
                taken = {h["episode"] for _, h in evrows if h["episode"]}
                n = 0
                for v, h in sorted(evrows, key=lambda r: r[0].published or FAR):
                    if not h["episode"] and not h["finale"]:
                        n += 1
                        while n in taken:
                            n += 1
                        h["episode"] = n; taken.add(n)
            # episodes: one per (event, number); the official or most-watched upload is the main one
            slots: dict = defaultdict(list)
            extras = []
            for v, h in rows:
                if h["role"] == "episode":
                    key = (h["event"] or "", 99 if (h["finale"] and not c.numbered) else (h["episode"] or 99))
                    slots[key].append((v, h))
                else:
                    extras.append(v)
            pos = 0
            for key in sorted(slots, key=lambda k: (_event_order(c, k[0]), k[1], min(v.published or FAR for v, _ in slots[k]))):
                group = sorted(slots[key], key=lambda vh: (not vh[1]["official"], -(vh[0].views or 0), vh[0].published or FAR))
                main, mh = group[0]
                pos += 1
                ep_label = ("Finale" if mh["finale"] and not mh["episode"] else f"Episode {mh['episode']}" if mh["episode"] else "Episode")
                lab = f"{key[0]} · {ep_label}" if key[0] else ep_label
                if c.each_is_event:
                    lab = re.sub(r"^the |\(.*?\)|bob does sports ?(x )?", "", main.title, flags=re.I).strip(" |-")[:60]
                s.add(GroupingVideo(grouping_id=sg.id, video_id=main.id, role="part_of", position=pos, label=lab[:80]))
                for alt, _ in group[1:]:
                    s.add(GroupingVideo(grouping_id=sg.id, video_id=alt.id, role="also_on", position=pos, label=lab[:80]))
                n_eps += 1
            for v in sorted(extras, key=lambda v: v.published or FAR):
                s.add(GroupingVideo(grouping_id=sg.id, video_id=v.id, role="related_to", position=1000, label=None))
        stats[c.key] = {"videos": len(hits), "episodes": n_eps, "seasons": len(by_season)}
        s.flush()
    return stats


def _event_order(c: Competition, name: str) -> int:
    if not name:
        return 0
    names = list(c.events.values())
    if name in names:
        return names.index(name) + 1
    m = re.search(r"(\d+)", name)
    return int(m.group(1)) if m else 50
