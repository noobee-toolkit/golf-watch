"""Channel RSS feeds: free, no key, the latest ~15 long-form uploads per channel.

Using playlist UULF<id> (instead of the channel feed) leaves out Shorts and live streams.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime

import httpx

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}


def long_form_feed_url(channel_id: str) -> str:
    return f"https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{channel_id[2:]}"


def parse_feed(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    out = []
    for entry in root.findall("a:entry", NS):
        vid = entry.findtext("yt:videoId", namespaces=NS)
        if not vid:
            continue
        group = entry.find("media:group", NS)
        out.append({
            "id": vid,
            "channel_id": entry.findtext("yt:channelId", namespaces=NS),
            "channel_name": entry.findtext("a:author/a:name", namespaces=NS) or "",
            "title": entry.findtext("a:title", namespaces=NS) or "",
            "published": datetime.fromisoformat(entry.findtext("a:published", namespaces=NS).replace("Z", "+00:00"))
            .replace(tzinfo=None),
            "description": group.findtext("media:description", namespaces=NS) if group is not None else None,
        })
    return out


def fetch_feed(channel_id: str, client: httpx.Client | None = None) -> list[dict]:
    c = client or httpx.Client(timeout=20)
    r = c.get(long_form_feed_url(channel_id))
    if r.status_code == 404:  # channel with no long-form uploads
        return []
    r.raise_for_status()
    return parse_feed(r.text)
