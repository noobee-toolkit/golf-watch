"""Pull every channel's full back catalogue, its playlists, and series search results
through the free YouTube Data API. Reads YOUTUBE_API_KEY from .env; never prints it.

    python3 tools/catalogue_pull.py            # writes data/import/catalogue.json.gz

Quota: about 1 unit per 50 videos, 100 per search. A full run is a few thousand of the
10,000 free daily units.
"""
from __future__ import annotations

import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://www.googleapis.com/youtube/v3/"
used = 0


def key() -> str:
    k = os.environ.get("YOUTUBE_API_KEY")
    if not k:
        for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("YOUTUBE_API_KEY="):
                k = line.split("=", 1)[1].strip().strip('"')
    if not k:
        sys.exit("No YOUTUBE_API_KEY in .env")
    return k


KEY = key()


class QuotaUsed(Exception):
    pass


def get(path: str, cost: int = 1, **params) -> dict:
    global used
    params["key"] = KEY
    url = API + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                used += cost
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 404:
                return {"items": []}
            if "quotaExceeded" in body:
                raise QuotaUsed(f"Daily quota used up after {used} units; saving what was fetched.")
            if e.code in (500, 503) and attempt < 3:
                time.sleep(2 * (attempt + 1)); continue
            print(f"  ! {path} {e.code}: {body[:160]}", flush=True)
            return {"items": []}
        except Exception as e:  # network blip
            if attempt < 3:
                time.sleep(2 * (attempt + 1)); continue
            print(f"  ! {path}: {e}", flush=True)
            return {"items": []}
    return {"items": []}


def playlist_items(pid: str, since: datetime | None = None, limit: int = 20000) -> list[dict]:
    out, token = [], None
    while len(out) < limit:
        p = {"part": "snippet,contentDetails", "playlistId": pid, "maxResults": 50}
        if token: p["pageToken"] = token
        d = get("playlistItems", **p)
        stop = False
        for it in d.get("items", []):
            sn, cd = it["snippet"], it.get("contentDetails", {})
            vid = cd.get("videoId") or sn.get("resourceId", {}).get("videoId")
            pub = cd.get("videoPublishedAt") or sn.get("publishedAt")
            if not vid or sn.get("title") in ("Private video", "Deleted video"):
                continue
            if since and pub and pub < since.strftime("%Y-%m-%dT%H:%M:%SZ"):
                stop = True; continue
            out.append({"id": vid, "title": sn.get("title"), "description": sn.get("description"),
                        "published": pub, "channel_id": sn.get("videoOwnerChannelId"),
                        "channel_name": sn.get("videoOwnerChannelTitle"), "pos": sn.get("position")})
        token = d.get("nextPageToken")
        if not token or stop:
            break
    return out


def main() -> None:
    state = {"videos": {}, "playlists": [], "searches": [], "chans": {}}
    try:
        _run(state)
        partial = False
    except QuotaUsed as e:
        print(e, flush=True)
        partial = True
    now = datetime.now(timezone.utc)
    out = ROOT / "data/import/catalogue.json.gz"
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump({"pulled": now.isoformat(), "partial": partial, "channels": list(state["chans"].values()),
                   "videos": list(state["videos"].values()), "playlists": state["playlists"],
                   "searches": state["searches"]}, f)
    print(f"DONE {'(partial) ' if partial else ''}{len(state['videos'])} videos, {used} units -> {out}", flush=True)
    if partial:
        sys.exit(3)  # loaded, but not a complete pull: try again after the quota resets


def _run(state: dict) -> None:
    plan = json.loads((ROOT / "data/import/plan.json").read_text())
    recent = plan.get("mode") == "recent"
    per_channel = 50 if recent else 20000
    now = datetime.now(timezone.utc)
    chans = state["chans"]
    chans.update({c["id"]: c for c in plan["channels"]})

    # 1. extra channels by handle
    for handle, grp in plan["extra_handles"].items():
        d = get("channels", part="snippet", forHandle="@" + handle)
        for it in d.get("items", []):
            if it["id"] not in chans:
                chans[it["id"]] = {"id": it["id"], "name": handle, "title": it["snippet"]["title"], "group": grp, "new": True}
                print(f"+ {handle} -> {it['snippet']['title']}", flush=True)

    videos: dict[str, dict] = state["videos"]
    playlists: list[dict] = state["playlists"]
    for i, c in enumerate(chans.values(), 1):
        grp = c["group"]
        since = None if grp in plan["full_groups"] else now - timedelta(days=plan["recent_days"].get(grp, 730))
        # long-form uploads only (UULF), falls back to all uploads (UU)
        items = playlist_items("UULF" + c["id"][2:], since, per_channel) or playlist_items("UU" + c["id"][2:], since, per_channel)
        for v in items:
            v["channel_id"] = c["id"]; v["channel_name"] = c["name"]
            videos[v["id"]] = v
        print(f"[{i}/{len(chans)}] {c['name']}: {len(items)} videos ({used} units)", flush=True)
        if grp == "creator" and not recent:
            token = None
            while True:
                p = {"part": "snippet,contentDetails", "channelId": c["id"], "maxResults": 50}
                if token: p["pageToken"] = token
                d = get("playlists", **p)
                for pl in d.get("items", []):
                    n = pl.get("contentDetails", {}).get("itemCount", 0)
                    if 2 <= n <= 200:
                        its = playlist_items(pl["id"])
                        playlists.append({"id": pl["id"], "channel_id": c["id"], "title": pl["snippet"]["title"],
                                          "video_ids": [x["id"] for x in its]})
                        for x in its:
                            videos.setdefault(x["id"], x)
                token = d.get("nextPageToken")
                if not token:
                    break

    # 2. series searches across all of YouTube
    searches = state["searches"]
    for q in plan["searches"]:
        token, ids = None, []
        for _ in range(1 if recent else 2):
            p = {"part": "snippet", "q": q, "type": "video", "maxResults": 50, "videoDuration": "long"}
            if token: p["pageToken"] = token
            d = get("search", cost=100, **p)
            for it in d.get("items", []):
                vid = it["id"]["videoId"]; sn = it["snippet"]
                ids.append(vid)
                videos.setdefault(vid, {"id": vid, "title": sn["title"], "description": sn["description"],
                                        "published": sn["publishedAt"], "channel_id": sn["channelId"],
                                        "channel_name": sn["channelTitle"], "from_search": q})
            token = d.get("nextPageToken")
            if not token:
                break
        searches.append({"q": q, "video_ids": ids})
        print(f"search '{q}': {len(ids)} ({used} units)", flush=True)

    # 3. durations, full descriptions, view counts
    ids = list(videos)
    for k in range(0, len(ids), 50):
        d = get("videos", part="contentDetails,statistics,snippet", id=",".join(ids[k:k + 50]))
        for it in d.get("items", []):
            v = videos[it["id"]]
            v["duration"] = it["contentDetails"].get("duration")
            v["views"] = int(it.get("statistics", {}).get("viewCount", 0) or 0)
            v["description"] = it["snippet"].get("description") or v.get("description")
            v["tags"] = it["snippet"].get("tags", [])[:20]
            v["live"] = it["snippet"].get("liveBroadcastContent")
        if k % 2500 == 0:
            print(f"details {k}/{len(ids)} ({used} units)", flush=True)


if __name__ == "__main__":
    main()
