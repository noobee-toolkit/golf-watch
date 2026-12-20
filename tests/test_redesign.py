"""The redesign's data: categories, skins and the new endpoints."""
from gw import facets, skins


def test_facets_read_titles():
    hit = lambda key, title: bool(facets.BY_KEY[key].rx.search(title))
    assert hit("break50", "Can I Break 50 With Tom Brady From The Front Tees?")
    assert hit("front_tees", "Can I Break 50 With Tom Brady From The Front Tees?")
    assert hit("scramble", "4 Man Scramble at Augusta")
    assert hit("alt_shot", "Alternate Shot vs Good Good")
    assert hit("bets", "Rick Shiels VS Peter Finch (Loser shaves off beard!)")
    assert not hit("skins", "Skincare routine")


def test_course_types():
    assert facets.course_type("St Andrews (Old Course and Links)") == "links"
    assert facets.course_type("Augusta National") == "parkland"
    assert facets.course_type("Barnbougle Lost Farms") == "links"


def test_skins_are_stable_and_never_spoiler_yellow():
    assert skins.person("Peter Finch") == skins.person("Peter Finch")
    assert skins.person("Peter Finch")["ac"] != skins.person("Rick Shiels")["ac"]
    every = [skins.person(n) for n in skins.PEOPLE] + list(skins.COURSES.values()) + list(skins.UNIVERSES.values()) + \
        [skins.FORMAT, skins.STAKES, skins.SERIES, skins.BRAND, skins.person("Someone New")]
    assert all(k["ac"].upper() != "#FFD25A" for k in every)
    assert skins.initials("Peter Finch") == "PF"


def test_endpoints(tmp_path, monkeypatch):
    monkeypatch.setenv("GW_DATABASE_URL", f"sqlite:///{tmp_path/'t.db'}")
    from gw import config, db
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{tmp_path/'t.db'}")
    db._engine = None if hasattr(db, "_engine") else None
    from fastapi.testclient import TestClient
    from gw.api import app
    c = TestClient(app)
    for u in ["/api/home", "/api/explore", "/api/map", "/api/facet/break50"]:
        assert c.get(u).status_code == 200, u
