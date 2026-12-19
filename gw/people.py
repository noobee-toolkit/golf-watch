"""Finding known players in titles, descriptions and transcripts by name and alias."""
from __future__ import annotations

import re
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Person, Video, VideoPerson


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", s.lower())


@lru_cache(maxsize=4096)
def _rx(term: str) -> re.Pattern:
    return re.compile(r"(?<![a-z0-9])" + re.escape(_norm(term)).replace(r"\ ", r"\s+") + r"(?![a-z0-9])")


def find_people(text: str, people: list[Person]) -> list[Person]:
    t = _norm(text or "")
    hits = []
    for p in people:
        terms = [p.name, *(p.aliases or [])]
        if any(_rx(term).search(t) for term in terms if term and len(term) >= 3):
            hits.append(p)
    return hits


def tag_video(s: Session, video: Video, people: list[Person] | None = None, extra_text: str = "") -> list[Person]:
    """Link players named in the title or description (unconfirmed until you or the extractor confirm)."""
    people = people if people is not None else list(s.scalars(select(Person)))
    found = find_people(f"{video.title}\n{video.description or ''}\n{extra_text}", people)
    have = {vp.person_id for vp in video.people}
    for p in found:
        if p.id not in have:
            video.people.append(VideoPerson(person_id=p.id, confirmed=False))
    return found
