from datetime import datetime

from fastapi.testclient import TestClient

from gw import db, lessons, tour
from gw.api import app
from gw.courses import find_course, hole_chapters, link_courses
from gw.models import Course, Product, Video
from gw.products import link_products, mentions_in


def test_hole_chapters():
    desc = "0:00 Intro\n2:10 Hole 1\n9:45 Hole 2 - par 5\nHole 3 (Par 3) 15:02\n1:02:33 H17\nnot a chapter 5:00"
    assert hole_chapters(desc) == {1: 130, 2: 585, 3: 902, 17: 3753}
    assert hole_chapters("2:10 Hole 1") == {}  # one mention is not a chapter list
    assert hole_chapters("3:00 1st hole\n6:00 2nd hole\n9:00 3rd hole") == {1: 180, 2: 360, 3: 540}


def test_find_course():
    cs = [Course(id=1, name="St Andrews (Old Course and Links)", aliases=["Old Course", "St Andrews"]),
          Course(id=2, name="Pebble Beach Golf Links", aliases=["Pebble Beach", "Pebble"])]
    assert find_course("The Major Cut @ The Old Course", cs).id == 1
    assert find_course("BREAKING PEBBLE Pt. 2", cs).id == 2
    assert find_course("Range session", cs) is None


def test_products_and_sponsors(s):
    s.add_all([Product(name="TaylorMade", brand="TaylorMade", category="brand", aliases=[]),
               Product(name="Rapsodo MLM2 Pro", brand="Rapsodo", category="launch monitor", aliases=["MLM2 Pro"]),
               Product(name="Rapsodo", brand="Rapsodo", category="brand", aliases=[])])
    s.add(Video(id="p0000000001", channel_name="X", title="MLM2 Pro vs TrackMan",
                description="Thanks to TaylorMade for sponsoring this video\nGear: TaylorMade Qi35"))
    s.flush()
    found = {p.name for p in mentions_in("MLM2 Pro from Rapsodo", list(s.query(Product)))}
    assert found == {"Rapsodo MLM2 Pro"}  # the model beats its bare brand
    assert link_products(s) == 2
    from gw.models import ProductMention
    sp = {m.product.name: m.sponsored for m in s.query(ProductMention)}
    assert sp == {"Rapsodo MLM2 Pro": False, "TaylorMade": True}


def test_lessons_and_tour():
    assert "fault:slice" in lessons.tags_for("Slice from an out-to-in path with the face open to it")
    assert set(lessons.tags_for("Stop chunking your chips")) >= {"fault:fat", "skill:short_game"}
    assert tour.tour_category("Round 2 Highlights | 2026 RBC Heritage")[0] == "highlights"
    assert tour.event_name("Round 2 Highlights | 2026 RBC Heritage Classic") == "2026 RBC Heritage Classic"


def test_library_api(tmp_path):
    db.engine(f"sqlite:///{tmp_path/'l.db'}")
    with db.session() as s:
        s.add(Course(name="Pebble Beach Golf Links", aliases=["Pebble"]))
        s.add(Video(id="c0000000001", channel_name="RandomGolfClubFilms", title="BREAKING PEBBLE Pt. 1", kind="course_vlog",
                    published=datetime(2026, 11, 1), description="1:00 Hole 1\n5:00 Hole 2\n9:00 Hole 3"))
        s.add(Video(id="l0000000001", channel_name="MeAndMyGolf", title="Fix your slice in 5 minutes", kind="lesson",
                    published=datetime(2026, 11, 2)))
        s.flush()
        assert link_courses(s) == {"videos_linked": 1, "hole_clips": 3}
        lessons.tag_lessons(s)
    c = TestClient(app)
    cs = c.get("/api/courses").json()
    detail = c.get(f"/api/courses/{cs[0]['id']}").json()
    assert detail["holes"]["2"][0]["start"] == 300
    assert c.get("/api/lessons?fault=slice").json()["videos"][0]["id"] == "l0000000001"
    assert c.get("/api/lessons?text=Slice from an out-to-in path").json()["videos"]
    pid = c.post("/api/playlists?name=Range").json()["id"]
    c.post(f"/api/playlists/{pid}/items", json={"video_id": "l0000000001", "start": 60, "end": 80})
    assert c.get(f"/api/playlists/{pid}").json()["items"][0]["start"] == 60
    assert c.get("/api/offline").json()["enabled"] is False
    assert c.post("/api/offline/l0000000001").status_code == 400
    assert c.get("/api/channels").status_code == 200
    assert c.get("/app2.js").status_code == 200
