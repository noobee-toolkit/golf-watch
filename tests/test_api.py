from datetime import datetime

from fastapi.testclient import TestClient

from gw import db
from gw.api import app
from gw.models import Person, SponsorSegment, Universe, Video


def test_api_flow(tmp_path):
    db.engine(f"sqlite:///{tmp_path/'a.db'}")
    with db.session() as s:
        s.add(Video(id="x0000000001", channel_name="Peter Finch Golf", title="I BROKE 70 at Kiawah!!", published=datetime(2026, 12, 1),
                    duration_s=3000, kind="break_x"))
        s.add(SponsorSegment(video_id="x0000000001", category="sponsor", start=60, end=120))
        s.add(Person(name="Peter Finch", aliases=[]))
        s.add(Universe(name="YGT"))
    c = TestClient(app)
    f = c.get("/api/feed").json()
    assert f["items"][0]["masked"] and "70" not in f["items"][0]["title"]
    v = c.get("/api/video/x0000000001").json()
    assert v["segments"][0]["category"] == "sponsor"
    c.post("/api/video/x0000000001/progress", json={"position_s": 900})
    assert c.get("/api/feed").json()["continue"][0]["id"] == "x0000000001"
    c.post("/api/video/x0000000001/progress", json={"position_s": 2990, "finished": True})
    assert c.get("/api/feed").json()["items"] == []
    w = c.get("/api/feed?include_watched=true").json()["items"][0]
    assert w["title"] == "I BROKE 70 at Kiawah!!" and not w["blur_thumb"]
    c.put("/api/settings", json={"spoiler_free": False})
    assert c.get("/api/settings").json()["spoiler_free"] is False
    assert c.get("/api/people").json()[0]["name"] == "Peter Finch"
    assert c.put("/api/universes/1?enabled=false").json()["ok"]
    assert c.get("/").status_code == 200 and c.get("/app.js").status_code == 200
