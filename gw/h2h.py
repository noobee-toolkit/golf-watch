"""Head-to-head records between players, from confirmed results only."""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Result, Video, VideoPerson


def records(s: Session, person_id: int) -> list[dict]:
    """Per opponent: wins, losses, halves for person_id. Team matches count for each opponent."""
    out = defaultdict(lambda: {"w": 0, "l": 0, "h": 0, "videos": []})
    results = s.scalars(select(Result).where(Result.confirmed.is_(True)))
    for r in results:
        sides = {vp.person_id: vp.side for vp in s.scalars(select(VideoPerson).where(VideoPerson.video_id == r.video_id))}
        mine = sides.get(person_id)
        if not mine:
            continue
        for other, side in sides.items():
            if other == person_id or not side or side == mine:
                continue
            rec = out[other]
            if r.winner_side == "halved":
                rec["h"] += 1
            elif r.winner_side == mine:
                rec["w"] += 1
            elif r.winner_side:
                rec["l"] += 1
            rec["videos"].append(r.video_id)
    return [{"opponent_id": k, **v} for k, v in out.items()]


def appearances(s: Session, person_id: int) -> list[dict]:
    q = (select(Video.channel_name, Video.id).join(VideoPerson).where(VideoPerson.person_id == person_id))
    by = defaultdict(int)
    for ch, _ in s.execute(q):
        by[ch] += 1
    return sorted(({"channel": k, "videos": v} for k, v in by.items()), key=lambda x: -x["videos"])
