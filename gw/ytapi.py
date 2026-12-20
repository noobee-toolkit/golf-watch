"""YouTube Data API v3 (key from Google Cloud project golf-watch). Free daily quota of 10,000 units.

Costs: playlistItems.list 1 unit per 50 videos, videos.list 1 unit per 50 videos,
channels.list 1 unit, search.list 100 units (only used once to resolve channel names).
"""
from __future__ import annotations

import re
from datetime import datetime

import httpx

from . import config

API = "https://www.googleapis.com/youtube/v3"


class QuotaError(RuntimeError):
    pass


def _get(client: httpx.Client, path: str, **params) -> dict:
    key = config.YOUTUBE_API_KEY or _db_key()
    if not key:
        raise RuntimeError("Add the YouTube API key in Settings (or YOUTUBE_API_KEY in .env)")
    r = client.get(f"{API}/{path}", params={**params, "key": key})
    if r.status_code == 403 and "quota" in r.text.lower():
        raise QuotaError(r.text)
    r.raise_for_status()
    return r.json()


_DUR = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def parse_duration(iso: str) -> int:
    m = _DUR.fullmatch(iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def resolve_channel(client: httpx.Client, name_or_handle: str) -> dict | None:
    """Handle (@name) costs 1 unit; a plain name falls back to search (100 units)."""
    if name_or_handle.startswith("@"):
        data = _get(client, "channels", part="snippet", forHandle=name_or_handle)
    else:
        data = _get(client, "channels", part="snippet", forHandle="@" + re.sub(r"\s+", "", name_or_handle))
        if not data.get("items"):
            found = _get(client, "search", part="snippet", type="channel", q=name_or_handle, maxResults=1)
            ids = [i["id"]["channelId"] for i in found.get("items", [])]
            if not ids:
                return None
            data = _get(client, "channels", part="snippet", id=ids[0])
    items = data.get("items") or []
    if not items:
        return None
    return {"id": items[0]["id"], "name": items[0]["snippet"]["title"]}


def uploads(client: httpx.Client, channel_id: str, max_videos: int = 500) -> list[dict]:
    """Back catalogue of long-form uploads, newest first."""
    out, token = [], None
    while len(out) < max_videos:
        data = _get(client, "playlistItems", part="snippet,contentDetails", maxResults=50,
                    playlistId="UULF" + channel_id[2:], **({"pageToken": token} if token else {}))
        for it in data.get("items", []):
            sn = it["snippet"]
            out.append({
                "id": it["contentDetails"]["videoId"], "channel_id": channel_id,
                "channel_name": sn.get("channelTitle", ""), "title": sn.get("title", ""),
                "description": sn.get("description"),
                "published": datetime.fromisoformat(
                    it["contentDetails"].get("videoPublishedAt", sn["publishedAt"]).replace("Z", "+00:00")
                ).replace(tzinfo=None),
            })
        token = data.get("nextPageToken")
        if not token:
            break
    return out[:max_videos]


def details(client: httpx.Client, video_ids: list[str]) -> dict[str, dict]:
    """Durations and full descriptions, 50 videos per unit."""
    out = {}
    for i in range(0, len(video_ids), 50):
        data = _get(client, "videos", part="contentDetails,snippet", id=",".join(video_ids[i:i + 50]))
        for it in data.get("items", []):
            out[it["id"]] = {"duration_s": parse_duration(it["contentDetails"].get("duration", "")),
                             "description": it["snippet"].get("description")}
    return out


def _db_key() -> str:
    from . import db
    with db.session() as s:
        return db.get_setting(s, "youtube_api_key") or ""
