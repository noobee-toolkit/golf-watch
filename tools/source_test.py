"""Does a discovery source actually find YouTube golf videos we don't already have?

Runs in the cloud job and writes site/data/source_test.json:
for each source, whether it answered, how many YouTube video links it gave, and how many of those are new to the library.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = {"User-Agent": "golf-watch/0.1 (personal, non-commercial)"}
YT = re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)([A-Za-z0-9_-]{11})")
SOURCES = {
    "reddit r/golf": "https://www.reddit.com/r/golf/search.json?q=youtube&restrict_sr=1&sort=top&t=month&limit=100",
    "reddit r/golf new": "https://www.reddit.com/r/golf/new.json?limit=100",
    "reddit YouTube golf search": "https://www.reddit.com/search.json?q=%22internet%20invitational%22%20OR%20YGT%20OR%20%22good%20good%22&sort=new&t=month&limit=100",
    "MyGolfSpy YouTube": "https://mygolfspy.com/youtube/",
    "Golf Digest The Feed": "https://www.golfdigest.com/search?q=the%20feed%20youtube%20golf",
    "GolfMagic": "https://www.golfmagic.com/golf-news",
}


def fetch(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # noqa: BLE001
        return 0, str(e)[:120]


def main(db: str, out: str) -> None:
    have = {r[0] for r in sqlite3.connect(db).execute("select id from video")}
    res = []
    for name, url in SOURCES.items():
        status, body = fetch(url)
        ids = set(YT.findall(body))
        # reddit JSON: also count posts at all, to tell "blocked" from "nothing linked"
        posts = len(re.findall(r'"kind":\s*"t3"', body)) if "reddit" in name else None
        res.append({"source": name, "status": status, "posts": posts, "videos": len(ids),
                    "new_to_library": len(ids - have), "examples": sorted(ids - have)[:5]})
        print(name, status, len(ids), "videos", len(ids - have), "new", flush=True)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps({"tested": datetime.now(timezone.utc).isoformat(), "results": res}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
