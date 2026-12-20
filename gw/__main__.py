"""Command line: python -m gw <command>

  init                      create the database
  seed                      load seeds/seed.json (players, universes)
  import-research FILE      load the research set (golfwatch_research_2026-12-19.json)
  catalogue-plan            write data/import/plan.json for tools/catalogue_pull.py
  catalogue-load FILE       load a catalogue pull (full back catalogues)
  avatars [--force]         channel pictures and banners (Data API, 1 unit per 50)
  competitions              rebuild competitions: seasons, events, episodes
  resolve-channels          turn imported channel names into YouTube channel ids (Data API)
  fetch                     latest uploads from channel feeds (free)
  backfill                  back catalogues via the Data API
  details                   durations/descriptions via the Data API
  sponsors                  SponsorBlock segments for the last 30 days
  stitch                    group multi-part videos and propose storylines
  tag                       link known players named in titles/descriptions
  courses                   load seeds/courses.json, link videos to courses and hole chapters
  geocode                   course coordinates from OpenStreetMap
  products                  load seeds/products.json and link product mentions
  lessons                   tag lesson videos with faults and skills (shared with Flagline)
  offline VIDEO_ID          download a copy for offline viewing / frame stepping (GW_OFFLINE=on)
  all                       tag, stitch, courses, products, lessons in one go
  extract [N]               read N videos with the local model (needs Ollama running)
  worker                    run fetch every 20 min, sponsors hourly, stitch nightly
  serve                     start the app on http://localhost:8765
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from sqlalchemy import select

from . import db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    from . import importer, pipeline, stitch
    from .models import Person, Video
    from .people import tag_video

    root = Path(__file__).resolve().parent.parent
    if cmd == "init":
        db.engine()
        print("Database ready:", db.config.DATABASE_URL)
    elif cmd == "seed":
        with db.session() as s:
            print(importer.seed(s, root / "seeds" / "seed.json"))
    elif cmd == "import-research":
        with db.session() as s:
            print(importer.import_research(s, Path(args[0])))
    elif cmd == "resolve-channels":
        with db.session() as s:
            print(pipeline.resolve_channels(s))
    elif cmd == "catalogue-plan":
        from . import catalogue
        with db.session() as s:
            print(catalogue.write_plan(s, args[0] if args else "full"))
    elif cmd == "catalogue-load":
        from . import catalogue
        with db.session() as s:
            print(catalogue.load(s, Path(args[0])))
    elif cmd == "discover":
        from . import discovery
        with db.session() as s:
            print(discovery.save(s))
    elif cmd == "competitions":
        from . import series
        with db.session() as s:
            print(series.build(s))
    elif cmd == "avatars":
        from . import avatars
        avatars.run(force="--force" in argv)
    elif cmd == "fetch":
        with db.session() as s:
            print("new videos:", pipeline.fetch_feeds(s))
    elif cmd == "backfill":
        with db.session() as s:
            print("new videos:", pipeline.backfill(s))
    elif cmd == "details":
        with db.session() as s:
            print("updated:", pipeline.fill_details(s))
    elif cmd == "sponsors":
        with db.session() as s:
            print("segments:", pipeline.refresh_sponsor_segments(s))
    elif cmd == "tag":
        with db.session() as s:
            people = list(s.scalars(select(Person)))
            n = sum(bool(tag_video(s, v, people)) for v in s.scalars(select(Video)))
            print("videos with players:", n)
    elif cmd == "stitch":
        with db.session() as s:
            print("multi-part groups:", stitch.save_multiparts(s))
            s.flush()
            print("storylines proposed:", stitch.propose_storylines(s))
    elif cmd in ("courses", "geocode", "products", "lessons", "offline", "all"):
        from . import courses, lessons, offline, products
        with db.session() as s:
            if cmd in ("courses", "all"):
                print("new courses:", courses.seed_courses(s, root / "seeds" / "courses.json")); s.flush()
                print(courses.link_courses(s))
            if cmd == "geocode":
                print("located:", courses.geocode(s))
            if cmd in ("products", "all"):
                print("new products:", products.seed_products(s, root / "seeds" / "products.json")); s.flush()
                print("mentions:", products.link_products(s))
            if cmd in ("lessons", "all"):
                print("lesson tags:", lessons.tag_lessons(s))
            if cmd == "offline":
                print(offline.download(s, args[0]).path)
            if cmd == "all":
                people = list(s.scalars(select(Person)))
                print("videos with players:", sum(bool(tag_video(s, v, people)) for v in s.scalars(select(Video))))
                s.flush(); print("multi-part:", stitch.save_multiparts(s)); s.flush()
                print("storylines proposed:", stitch.propose_storylines(s)); s.flush()
                from . import series
                print("competitions:", series.build(s))
    elif cmd == "extract":
        from .extract import extract_video
        n = int(args[0]) if args else 10
        with db.session() as s:
            todo = list(s.scalars(select(Video).where(Video.extracted_at.is_(None),
                                                      Video.kind.in_(["match", "multipart", "event_episode", "break_x"]))
                                  .order_by(Video.published.desc()).limit(n)))
            for v in todo:
                print(v.id, extract_video(s, v))
                s.commit()
    elif cmd == "worker":
        def _daily(s):
            from . import courses, lessons, products
            people = list(s.scalars(select(Person)))
            for v in s.scalars(select(Video).where(Video.published >= __import__("datetime").datetime.utcnow()
                                                   - __import__("datetime").timedelta(days=3))):
                tag_video(s, v, people)
            s.flush()
            details = pipeline.fill_details(s)
            s.flush()
            return {"details": details, "multipart": stitch.save_multiparts(s), "storylines": stitch.propose_storylines(s),
                    "courses": courses.link_courses(s), "products": products.link_products(s),
                    "lessons": lessons.tag_lessons(s)}

        def _extract(s):
            import httpx as _h
            from .extract import extract_video
            try:
                _h.get(db.config.OLLAMA_URL + "/api/tags", timeout=3).raise_for_status()
            except Exception:
                return "Ollama not running; skipped"
            todo = list(s.scalars(select(Video).where(Video.extracted_at.is_(None),
                                                      Video.kind.in_(["match", "multipart", "event_episode", "break_x"]))
                                  .order_by(Video.published.desc()).limit(10)))
            for v in todo:
                extract_video(s, v)
                s.commit()
            return f"{len(todo)} videos read"

        last = {"fetch": 0, "sponsors": 0, "stitch": 0, "extract": 0}
        while True:
            now = time.time()
            for job, every, fn in (("fetch", 1200, pipeline.fetch_feeds), ("sponsors", 3600, pipeline.refresh_sponsor_segments),
                                   ("stitch", 86400, _daily), ("extract", 21600, _extract)):
                if now - last[job] >= every:
                    try:
                        with db.session() as s:
                            logging.info("%s: %s", job, fn(s))
                    except Exception as e:  # keep the worker alive
                        logging.exception("%s failed: %s", job, e)
                    last[job] = now
            time.sleep(30)
    elif cmd == "export":
        from . import export
        print(export.build(argv[1] if len(argv) > 1 else "site"))
    elif cmd == "serve":
        import uvicorn
        uvicorn.run("gw.api:app", host="0.0.0.0", port=8765)
    else:
        print("unknown command", cmd)
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
