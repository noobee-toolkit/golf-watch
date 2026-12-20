"""Builds the static Golf Watch site: the web app plus every page's data as JSON files.

GitHub Pages serves it, so phones, PCs and TVs need no server. Per-device things (what you've watched, where you
stopped, settings, playlists) live on each device; web/static.js answers those. Run: python -m gw export site
"""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from sqlalchemy import select

from . import db, facets
from .models import Course, Grouping, LessonTag, Person, Product, Universe, Video

WEB = Path(__file__).resolve().parent.parent / "web"


def key(path: str) -> str:
    """The same mapping as staticKey() in web/static.js: /feed2?kind=x -> feed2__kind-x.json"""
    p = path.lstrip("/").replace("?", "__").replace("&", "_").replace("=", "-")
    return re.sub(r"[^A-Za-z0-9_./-]", "_", p) + ".json"


def build(out: str = "site", app_remote: str | None = None) -> dict:
    import logging
    logging.getLogger("httpx").setLevel(logging.WARNING)
    os.environ["GW_REQUIRE_AUTH"] = "0"
    os.environ.setdefault("GW_HOME_LIMIT", "200")
    from fastapi.testclient import TestClient
    from .api import app
    with db.session() as s:
        db.set_setting(s, "spoiler_free", False)  # export plain titles; each device masks for itself
        db.set_setting(s, "hide_shorts", True)
        vids = [v for (v,) in s.execute(select(Video.id).where(Video.is_short.is_(False)))]
        people = [p.id for p in s.scalars(select(Person))]
        groups = [g.id for g in s.scalars(select(Grouping).where(Grouping.kind.in_(("storyline", "multipart", "series", "event"))))]
        comps = [g.id for g in s.scalars(select(Grouping).where(Grouping.kind == "competition"))]
        unis = [u.id for u in s.scalars(select(Universe))]
        courses = [c.id for c in s.scalars(select(Course))]
        prods = [p.id for p in s.scalars(select(Product))]
        tags = sorted({t for (t,) in s.execute(select(LessonTag.tag).distinct())})
    c = TestClient(app)
    paths = ["/competitions", "/collections", "/suggested"] + [f"/competition/{i}" for i in comps]
    paths += ["/home", "/explore", "/map", "/people", "/courses", "/products", "/channels", "/universes", "/tour/week",
             "/groupings?kind=multipart", "/groupings?kind=storyline", "/lessons", "/settings"]
    paths += [f"/feed2?kind={k}" for k in ("match,multipart", "event_episode", "break_x", "course_vlog", "podcast")]
    paths += ["/feed2?region=UK"]
    paths += [f"/facet/{f.key}" for f in facets.F]
    paths += [f"/course/{i}" for i in courses] + [f"/universe/{i}" for i in unis]
    paths += [f"/player/{i}" for i in people] + [f"/people/{i}" for i in people]
    paths += [f"/story/{i}" for i in groups] + [f"/groupings/{i}" for i in groups]
    paths += [f"/products/{i}?include_sponsored=true" for i in prods]
    paths += [f"/lessons?fault={t[6:]}" if t.startswith("fault:") else f"/lessons?tag={t}" for t in tags]
    paths += [f"/video/{v}" for v in vids] + [f"/video/{v}/connected" for v in vids]
    root = Path(out)
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(WEB, root)
    data = root / "data"
    n = bad = 0
    # the library doesn't change while exporting: build the shared indexes once, not once per page
    from . import api_explore as _ax, facets as _fx
    _fx._cache["frozen"] = True
    _ax._HP["frozen"] = True
    _ax._pic("")
    _ax._PIC["frozen"] = True
    for p in paths:
        r = c.get("/api" + p)
        if r.status_code != 200:
            bad += 1
            continue
        f = data / key(p)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(r.json(), separators=(",", ":"), default=str), encoding="utf-8")
        n += 1
    # the app in static mode: relative paths, and static.js answers per-device calls
    html = (root / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/', 'href="').replace('src="/', 'src="')
    html = html.replace('<script src="app.js"></script>', '<script>window.GW_STATIC = 1;' + (f"window.GW_APP = 1; window.GW_REMOTE = '{app_remote}';" if app_remote else '') + '</script>\n  <script src="static.js"></script>\n  <script src="app.js"></script>')
    # version stamp on our own files, so browsers fetch the new ones after each build
    import re as _re, time as _time
    stamp = str(int(_time.time()))
    html = _re.sub(r'(src|href)="((?:art|app|app2|pages|static)\.js|style\.css)"', lambda m: f'{m.group(1)}="{m.group(2)}?v={stamp}"', html)
    (root / "index.html").write_text(html, encoding="utf-8")
    (root / ".nojekyll").write_text("")
    from datetime import datetime, timezone
    (data / "built.json").write_text(json.dumps({"built": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(), "pages": n}))
    with db.session() as s:
        db.set_setting(s, "spoiler_free", True)
    return {"pages": n, "failed": bad}
