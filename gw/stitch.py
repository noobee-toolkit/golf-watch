"""Grouping videos that belong together.

1. Multi-part on one channel: "Part 2", "Pt 3", "(2/3)", "Holes 10-18", "Back 9".
2. Next-part pointers in descriptions: a link to another video saying it continues there.
3. Storylines (unofficial): the same pair of players meeting across videos and channels
   within a window, without an official series covering them. Proposed to the review queue.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import timedelta
from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Grouping, GroupingVideo, Person, ReviewItem, Video, VideoPerson

PART_RX = [
    (re.compile(r"\b(?:part|pt\.?)\s*(\d+)\b", re.I), lambda m: int(m.group(1))),
    (re.compile(r"\(\s*(\d+)\s*/\s*\d+\s*\)"), lambda m: int(m.group(1))),
    (re.compile(r"\bholes?\s*1\s*-\s*9\b|\bfront\s*(9|nine)\b", re.I), lambda m: 1),
    (re.compile(r"\bholes?\s*10\s*-\s*18\b|\bback\s*(9|nine)\b", re.I), lambda m: 2),
]
STRIP_RX = re.compile(r"\b(?:part|pt\.?)\s*\d+\b|\(\s*\d+\s*/\s*\d+\s*\)|\bholes?\s*\d+\s*-\s*\d+\b|"
                      r"\b(front|back)\s*(9|nine)\b|[|:\-–—!?.,'\"()#]", re.I)
LINK_RX = re.compile(r"(?:youtu\.be/|youtube\.com/watch\?v=)([A-Za-z0-9_-]{11})")
POINTER_WORDS = re.compile(r"(?i)\b(part\s*\d|next|continue[sd]?|back\s*9|front\s*9|holes?\s*\d+|watch .* on)\b")


def part_number(title: str) -> int | None:
    for rx, fn in PART_RX:
        m = rx.search(title or "")
        if m:
            return fn(m)
    return None


def base_title(title: str) -> str:
    return " ".join(STRIP_RX.sub(" ", title.lower()).split())


def _similar(a: str, b: str) -> float:
    wa, wb = set(a.split()), set(b.split())
    return len(wa & wb) / max(1, len(wa | wb))


def _tag(title: str) -> str:
    """The series tag after a '|' or '-', e.g. 'BREAKING PEBBLE Pt. 2' -> 'breaking pebble'."""
    parts = re.split(r"\s[|–—-]\s", title)
    tagged = [base_title(p) for p in parts[1:] if part_number(p) is not None]
    return tagged[0] if tagged else ""


def _belongs(a: Video, b: Video) -> bool:
    if _similar(base_title(a.title), base_title(b.title)) >= 0.5:
        return True
    ta, tb = _tag(a.title), _tag(b.title)
    return bool(ta) and ta == tb


def find_multiparts(videos: list[Video], window_days: int = 21) -> list[list[Video]]:
    """Numbered parts, across channels (collaborators often post Part 1 and Part 2 on each other's
    channels), plus an unnumbered first part just before a 'Part 2'."""
    dated = sorted((v for v in videos if v.published), key=lambda v: v.published)
    numbered = [v for v in dated if part_number(v.title) is not None]
    groups, used = [], set()
    for v in numbered:
        if v.id in used:
            continue
        grp = [v]
        for w in numbered:
            if w is v or w.id in used or abs(w.published - v.published) > timedelta(days=window_days):
                continue
            if _belongs(v, w) and part_number(w.title) != part_number(v.title):
                grp.append(w)
        # a Part 2 with no Part 1 found: look for an unnumbered video just before it
        if min(part_number(x.title) for x in grp) >= 2:
            first = min(grp, key=lambda x: x.published)
            for w in reversed(dated):
                if w.published >= first.published or w.id in used or part_number(w.title) is not None:
                    continue
                if first.published - w.published > timedelta(days=window_days):
                    break
                if _similar(base_title(w.title), base_title(first.title)) >= 0.6:
                    grp.append(w)
                    break
        if len(grp) > 1:
            used.update(x.id for x in grp)
            groups.append(sorted(grp, key=lambda x: (part_number(x.title) or 1, x.published)))
    return groups


def description_pointers(videos: list[Video]) -> list[tuple[str, str]]:
    """(from_video, to_video) where a description links onward with 'part 2'/'continued' wording."""
    known = {v.id for v in videos}
    out = []
    for v in videos:
        for line in (v.description or "").splitlines():
            if POINTER_WORDS.search(line):
                for target in LINK_RX.findall(line):
                    if target in known and target != v.id:
                        out.append((v.id, target))
    return out


def _grouped_video_ids(s: Session, kinds=("multipart", "series", "event", "storyline")) -> set[str]:
    q = select(GroupingVideo.video_id).join(Grouping).where(Grouping.kind.in_(kinds))
    return set(s.scalars(q))


def save_multiparts(s: Session) -> int:
    videos = list(s.scalars(select(Video)))
    already = _grouped_video_ids(s, ("multipart",))
    n = 0
    for grp in find_multiparts(videos):
        if any(v.id in already for v in grp):
            continue
        g = Grouping(kind="multipart", name=grp[0].title, official=True, confirmed=False)
        for i, v in enumerate(grp):
            g.items.append(GroupingVideo(video_id=v.id, position=i, label=f"Part {i + 1}"))
            v.kind = "multipart"
        s.add(g)
        n += 1
    # cross-channel continuations from description links
    for a, b in description_pointers(videos):
        if a in already or b in already:
            continue
        s.add(ReviewItem(kind="grouping", video_id=a, confidence=0.6,
                         proposal={"type": "multipart", "videos": [a, b], "why": "description links onward"}))
    return n


def storyline_candidates(s: Session, window_days: int = 180, min_meetings: int = 2) -> list[dict]:
    """Pairs of players who meet in >= min_meetings videos within the window, across channels."""
    rows = s.execute(select(VideoPerson.person_id, Video).join(Video)).all()
    by_video: dict[str, tuple[Video, set[int]]] = {}
    for pid, v in rows:
        by_video.setdefault(v.id, (v, set()))[1].add(pid)
    official = _grouped_video_ids(s, ("series", "event"))
    meetings = defaultdict(list)
    for vid, (v, pids) in by_video.items():
        if vid in official or v.kind in ("lesson", "gear", "podcast", "tour"):
            continue
        for a, b in combinations(sorted(pids), 2):
            meetings[(a, b)].append(v)
    names = {p.id: p.name for p in s.scalars(select(Person))}
    out = []
    for (a, b), vids in meetings.items():
        vids.sort(key=lambda v: v.published or 0)
        # keep runs where consecutive meetings are within the window
        run = [vids[0]]
        for v in vids[1:]:
            if v.published and run[-1].published and v.published - run[-1].published <= timedelta(days=window_days):
                run.append(v)
            else:
                if len(run) >= min_meetings:
                    out.append({"people": [names[a], names[b]], "videos": [x.id for x in run]})
                run = [v]
        if len(run) >= min_meetings:
            out.append({"people": [names[a], names[b]], "videos": [x.id for x in run]})
    return out


def propose_storylines(s: Session) -> int:
    existing = {tuple(sorted(r.proposal.get("videos", []))) for r in s.scalars(
        select(ReviewItem).where(ReviewItem.kind == "grouping"))}
    n = 0
    for c in storyline_candidates(s):
        key = tuple(sorted(c["videos"]))
        if key in existing:
            continue
        s.add(ReviewItem(kind="grouping", confidence=0.5, proposal={
            "type": "storyline", "name": f"{c['people'][0]} vs {c['people'][1]}", **c}))
        n += 1
    return n


def accept_grouping(s: Session, item: ReviewItem, name: str | None = None) -> Grouping:
    p = item.proposal
    kind = p.get("type", "storyline")
    g = Grouping(kind=kind, name=name or p.get("name") or "Untitled", official=kind != "storyline", confirmed=True)
    vids = {v.id: v for v in s.scalars(select(Video).where(Video.id.in_(p["videos"])))}
    ordered = sorted(p["videos"], key=lambda i: vids[i].published if i in vids and vids[i].published else 0)
    for i, vid in enumerate(ordered):
        g.items.append(GroupingVideo(video_id=vid, position=i))
    s.add(g)
    item.status = "accepted"
    return g
