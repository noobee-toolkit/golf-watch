"""Video type from title (and channel group). Rules first; the extractor can correct later."""
from __future__ import annotations

import re

KINDS = {
    "match": "One-off match",
    "multipart": "Multi-part match",
    "event_episode": "Competition / event",
    "break_x": "Break-X challenge",
    "course_vlog": "Course vlog or trip",
    "lesson": "Lesson",
    "gear": "Gear",
    "tour": "Tour",
    "podcast": "Podcast / talk",
    "other": "Other",
}

_R = lambda p: re.compile(p, re.I)  # noqa: E731
RULES: list[tuple[str, re.Pattern]] = [
    ("podcast", _R(r"\bpodcast\b|\bep(isode)?\.?\s*\d+\s*[-|:]|\bQ&A\b")),
    ("break_x", _R(r"\b(can (i|we|he|she|they) )?break\s*\d{2,3}\b|\bbreak\s*(par|1\d\d)\b|\bshoot\s*(under|below)\s*\d{2}\b")),
    ("multipart", _R(r"\bpart\s*\d+\b|\bpt\.?\s*\d+\b|\(\s*\d+\s*/\s*\d+\s*\)|\bholes?\s*(1\s*-\s*9|10\s*-\s*18|1-6|7-12|13-18)\b|\bback\s*9\b|\bfront\s*9\b")),
    ("event_episode", _R(r"\b(YGT|your golf tour|internet invitational|tour championship|invitational|major|qualifier|round\s*[1-4]|final(e)?|event\s*\d+|cup|open)\b")),
    ("match", _R(r"\bvs\.?\b|\bv\s|\bversus\b|\bmatch(play)?\b|\bscramble\b|\b2\s*v\s*2\b|\bhead\s*to\s*head\b|\bgolf battle\b|\bskins\b")),
    ("lesson", _R(r"\bhow to\b|\blesson\b|\bdrill(s)?\b|\btips?\b|\bfix (your|my)\b|\bswing\b.*\b(easy|simple)\b|\bbeginner")),
    ("gear", _R(r"\breview\b|\bvs\b.*\b(driver|irons?|putter|wedge|ball)s?\b|\bnew (driver|irons?|putter)\b|\bwhat'?s in (the|my) bag\b|\bWITB\b|\bfitting\b|\btested\b")),
    ("course_vlog", _R(r"\bcourse vlog\b|\bvlog\b|\b(at|@) (the )?\w+|\bgolf trip\b|\bevery hole\b|\bplaying (the|a) \w+")),
]


def classify(title: str, channel_group: str = "creator") -> str:
    if channel_group == "tour":
        return "tour"
    for kind, rx in RULES:
        if rx.search(title or ""):
            # "vs" on a gear channel means a product comparison
            if kind == "match" and channel_group == "gear":
                return "gear"
            if kind == "event_episode" and channel_group == "lessons":
                continue
            return kind
    if channel_group == "lessons":
        return "lesson"
    if channel_group == "gear":
        return "gear"
    return "other"
