"""Reads a video's title, description and transcript window with a LOCAL model (Ollama),
so it costs nothing beyond electricity. Answers it is unsure of go to the review queue.

Order: description -> opening minutes (players, format, course) -> closing minutes (result,
next part). Frames/scorecards are a later step.
"""
from __future__ import annotations

import json
from datetime import datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config, transcripts
from .models import Course, Person, Result, ReviewItem, Video, VideoPerson
from .people import find_people

PROMPT = """You read golf YouTube videos and record facts. Answer ONLY with JSON matching:
{{"players": [{{"name": str, "side": "A"|"B"|null}}], "format": str|null,
 "course": str|null, "result": {{"winner_side": "A"|"B"|"halved"|null, "summary": str|null}},
 "next_part_hint": str|null, "confidence": number between 0 and 1}}
Rules: only names actually spoken or written; format is e.g. "stroke play", "match play",
"2v2 scramble", "alternate shot", "Break 50"; if the result is not clearly stated, use nulls.
Known players (prefer these spellings): {known}

TITLE: {title}
CHANNEL: {channel}
DESCRIPTION (first 1500 chars): {description}
OPENING MINUTES: {head}
CLOSING MINUTES: {tail}
"""


def ask_local_model(prompt: str, client: httpx.Client | None = None) -> dict:
    c = client or httpx.Client(timeout=300)
    r = c.post(f"{config.OLLAMA_URL}/api/generate",
               json={"model": config.OLLAMA_MODEL, "prompt": prompt, "format": "json", "stream": False,
                     "options": {"temperature": 0}})
    r.raise_for_status()
    return json.loads(r.json()["response"])


def build_prompt(v: Video, known: list[str], head: str = "", tail: str = "") -> str:
    return PROMPT.format(known=", ".join(known[:200]), title=v.title, channel=v.channel_name,
                         description=(v.description or "")[:1500], head=head[:6000], tail=tail[:5000])


def apply(s: Session, v: Video, ans: dict) -> None:
    conf = float(ans.get("confidence") or 0)
    people = list(s.scalars(select(Person)))
    by_name = {p.name.lower(): p for p in people}
    unknown = []
    for pl in ans.get("players") or []:
        name = (pl.get("name") or "").strip()
        match = by_name.get(name.lower()) or next(iter(find_people(name, people)), None)
        if not match:
            unknown.append(name)
            continue
        vp = next((x for x in v.people if x.person_id == match.id), None)
        if not vp:
            vp = VideoPerson(person_id=match.id)
            v.people.append(vp)
        vp.side = pl.get("side") or vp.side
        vp.confirmed = vp.confirmed or conf >= config.REVIEW_THRESHOLD
    if unknown:
        s.add(ReviewItem(kind="players", video_id=v.id, confidence=conf, proposal={"new_people": unknown}))
    if ans.get("format"):
        v.fmt = ans["format"]
    if ans.get("course"):
        c = s.scalar(select(Course).where(Course.name == ans["course"]))
        if not c:
            s.add(ReviewItem(kind="course", video_id=v.id, confidence=conf, proposal={"course": ans["course"]}))
        else:
            v.course_id = c.id
    res = ans.get("result") or {}
    if res.get("winner_side") or res.get("summary"):
        r = Result(video_id=v.id, winner_side=res.get("winner_side"), summary=res.get("summary"),
                   confidence=conf, confirmed=False)
        s.add(r)
        s.add(ReviewItem(kind="result", video_id=v.id, confidence=conf, proposal=res))
    if ans.get("next_part_hint"):
        s.add(ReviewItem(kind="grouping", video_id=v.id, confidence=conf,
                         proposal={"type": "multipart", "videos": [v.id], "hint": ans["next_part_hint"]}))
    v.extracted_at = datetime.utcnow()


def extract_video(s: Session, v: Video, use_transcript: bool = True, client: httpx.Client | None = None) -> dict:
    head = tail = ""
    if use_transcript:
        lines = transcripts.fetch(v.id)
        if lines:
            w = transcripts.window(lines, v.duration_s)
            head, tail = w["head"], w["tail"]
    known = [p.name for p in s.scalars(select(Person))]
    ans = ask_local_model(build_prompt(v, known, head, tail), client)
    apply(s, v, ans)
    return ans
