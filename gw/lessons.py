"""Lesson library on one skill map shared with Flagline (Train sections + swing-analyser faults).

Flagline calls  /api/lessons?fault=slice  (or opens  /#/lessons/fault:slice ) when its analyser flags a fault.
"""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import LessonTag, Video

# tag -> (label, Flagline section, title/description pattern)
TAGS: dict[str, tuple[str, str, str]] = {
    "fault:slice": ("Slice", "long", r"slic(e|ing)|fade too much|out[- ]to[- ]in"),
    "fault:hook": ("Hook", "long", r"hook(s|ing)?|snap hook|duck hook"),
    "fault:push": ("Push", "long", r"\bpush(es|ing)?\b"),
    "fault:pull": ("Pull", "long", r"\bpull(s|ing)?\b"),
    "fault:fat": ("Fat shots", "long", r"\bfat (shots?|strikes?)|hitting (it )?fat|chunk(s|ing|ed)?|ground first"),
    "fault:thin": ("Thin shots", "long", r"\bthin (shots?|strikes?)|hitting (it )?thin|skull"),
    "fault:top": ("Topping", "long", r"\btop(ping|ped)? (the ball|shots?)"),
    "fault:shank": ("Shanks", "long", r"shank"),
    "fault:over_the_top": ("Over the top", "long", r"over the top|ott\b|casting from the top"),
    "fault:early_extension": ("Early extension", "long", r"early extension|standing up|losing posture"),
    "fault:sway": ("Sway / slide", "long", r"\bsway|\bslid(e|ing) (your|the) hips"),
    "fault:reverse_pivot": ("Reverse pivot", "long", r"reverse pivot"),
    "fault:flip": ("Flipping / scooping", "short", r"\bflip(ping)?\b|scoop(ing)?|adding loft"),
    "fault:chicken_wing": ("Chicken wing", "long", r"chicken wing"),
    "fault:strike": ("Strike / low point", "long", r"low point|strike (the ball|it) (pure|better|first)|ball[- ]first|compress"),
    "skill:driver": ("Driver", "long", r"\bdriv(er|ing)\b|off the tee|tee shots?"),
    "skill:irons": ("Irons", "long", r"\birons?\b|iron play"),
    "skill:short_game": ("Chipping and pitching", "short", r"chip(s|ping)?\b|pitch(es|ing)?\b|short game|wedge(s| play)"),
    "skill:bunker": ("Bunkers", "short", r"bunker|sand shot"),
    "skill:putting": ("Putting", "putting", r"putt(s|ing|er)?\b|green reading|lag"),
    "skill:tempo": ("Tempo and rhythm", "tempo", r"tempo|rhythm|transition|sequenc"),
    "skill:strategy": ("Course strategy", "strategy", r"strateg|course management|lower (your )?scores? without|think(ing)? (your way|smarter)"),
    "skill:fundamentals": ("Grip, set-up, alignment", "fundamentals", r"\bgrip\b|set[- ]?up|address position|posture|alignment|ball position|stance"),
}
_RX = {k: re.compile(v[2], re.I) for k, v in TAGS.items()}


def tags_for(title: str, description: str = "") -> list[str]:
    text = f"{title}\n{(description or '')[:400]}"
    return [k for k, rx in _RX.items() if rx.search(text)]


def tag_lessons(s: Session) -> int:
    have = {(t.video_id, t.tag) for t in s.scalars(select(LessonTag))}
    n = 0
    for v in s.scalars(select(Video).where(Video.kind == "lesson")):
        for tag in tags_for(v.title, v.description or ""):
            if (v.id, tag) not in have:
                s.add(LessonTag(video_id=v.id, tag=tag))
                n += 1
    return n
