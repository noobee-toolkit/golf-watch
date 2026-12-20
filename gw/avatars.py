"""Channel pictures and banners from the YouTube Data API (channels.list: 1 unit per 50 channels)."""
from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request

from sqlalchemy import select

from . import db
from .models import Channel

log = logging.getLogger(__name__)
API = "https://www.googleapis.com/youtube/v3/channels"


def _key() -> str | None:
    k = os.environ.get("YOUTUBE_API_KEY")
    if k:
        return k
    with db.session() as s:
        return db.get_setting(s, "youtube_api_key")


def run(force: bool = False) -> int:
    key = _key()
    if not key:
        log.info("avatars: no API key, skipped")
        return 0
    with db.session() as s:
        chans = [c for c in s.scalars(select(Channel)) if c.id.startswith("UC") and (force or not c.avatar)]
        n = 0
        for i in range(0, len(chans), 50):
            batch = {c.id: c for c in chans[i:i + 50]}
            q = urllib.parse.urlencode({"part": "snippet,brandingSettings", "id": ",".join(batch), "maxResults": 50, "key": key})
            try:
                with urllib.request.urlopen(f"{API}?{q}", timeout=30) as r:
                    data = json.load(r)
            except Exception as e:  # quota or network: keep what we have
                log.warning("avatars: stopped (%s)", str(e)[:120])
                break
            for it in data.get("items", []):
                c = batch.get(it["id"])
                th = it.get("snippet", {}).get("thumbnails", {})
                url = (th.get("high") or th.get("medium") or th.get("default") or {}).get("url")
                if c and url:
                    c.avatar = url
                    b = it.get("brandingSettings", {}).get("image", {}).get("bannerExternalUrl")
                    c.banner = (b + "=w1600-fcrop64=1,00005a57ffffa5a8-k-c0xffffffff-no-nd-rj") if b else None
                    n += 1
        s.commit()
    log.info("avatars: %d channel pictures", n)
    return n


def person_pictures(s) -> dict[str, str]:
    """Player name -> picture: their own channel's picture."""
    from .models import Person
    av = {c.id: c.avatar for c in s.scalars(select(Channel)) if c.avatar}
    byname = {c.name: c.avatar for c in s.scalars(select(Channel)) if c.avatar}
    out = {}
    for p in s.scalars(select(Person)):
        if p.home_channel_id and av.get(p.home_channel_id):
            out[p.name] = av[p.home_channel_id]
    from .api_explore import _home_people
    for ch, name in _home_people(s).items():
        if name not in out and byname.get(ch):
            out[name] = byname[ch]
    return out
