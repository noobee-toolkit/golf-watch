"""SponsorBlock: community-marked sponsor reads, intros and outros. Open API, no key.

The player jumps past these using YouTube's own player controls (seekTo); nothing is hidden or redrawn.
"""
from __future__ import annotations

import json

import httpx

API = "https://sponsor.ajay.app/api/skipSegments"
CATEGORIES = ["sponsor", "selfpromo", "interaction", "intro", "outro"]


def segments(video_id: str, client: httpx.Client | None = None) -> list[dict]:
    c = client or httpx.Client(timeout=15)
    r = c.get(API, params={"videoID": video_id, "categories": json.dumps(CATEGORIES)})
    if r.status_code == 404:  # nothing submitted for this video
        return []
    r.raise_for_status()
    return [{"category": s["category"], "start": s["segment"][0], "end": s["segment"][1]} for s in r.json()]
