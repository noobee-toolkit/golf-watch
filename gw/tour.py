"""Tour content split into clear categories, and the 'this week' view."""
from __future__ import annotations

import re

TOUR_CATS = [
    ("full_round", "Full rounds", re.compile(r"(?i)full (round|broadcast|coverage)|every shot|all shots|condensed|round [1-4] (in full|full)")),
    ("highlights", "Highlights", re.compile(r"(?i)highlights?|best shots|top \d+ shots|recap")),
    ("shot", "Shots of the day", re.compile(r"(?i)shot of the (day|week|year)|hole[- ]in[- ]one|albatross|eagle|incredible shot")),
    ("interview", "Interviews and press", re.compile(r"(?i)interview|press conference|presser|speaks|reacts|after (his|her) round")),
    ("feature", "Features and docs", re.compile(r"(?i)documentary|behind the scenes|story of|inside|access|feature")),
    ("practice", "Practice and gear", re.compile(r"(?i)practice|range session|warm[- ]?up|witb|what'?s in the bag")),
]


def tour_category(title: str) -> tuple[str, str]:
    for key, label, rx in TOUR_CATS:
        if rx.search(title or ""):
            return key, label
    return "other", "Other tour"


_EVENT = re.compile(r"\|\s*([^|]*\b(Championship|Open|Classic|Invitational|Masters|Cup|Tournament|Challenge)\b[^|]*)", re.I)


def event_name(title: str) -> str | None:
    m = _EVENT.search(title or "")
    return " ".join(m.group(1).split()) if m else None
