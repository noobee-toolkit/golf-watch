from datetime import datetime, timedelta
from pathlib import Path

from gw import feeds, handicap, spoilers, stitch, transcripts, ytapi
from gw.classify import classify
from gw.importer import parse_ago, parse_length
from gw.models import Person, Video, VideoPerson
from gw.people import find_people

FIX = Path(__file__).parent / "fixtures"


def test_feed_parse():
    items = feeds.parse_feed((FIX / "feed.xml").read_text())
    assert items[0]["id"] == "abcdefghijk" and items[0]["channel_id"] == "UCabc123"
    assert "Part 2" in items[0]["description"]
    assert feeds.long_form_feed_url("UCabc123") .endswith("playlist_id=UULFabc123")


def test_duration():
    assert ytapi.parse_duration("PT1H54M11S") == 6851
    assert ytapi.parse_duration("PT45S") == 45


def test_classify():
    assert classify("Rick Shiels VS Peter Finch") == "match"
    assert classify("Can I Break 50 with Sergio Garcia?") == "break_x"
    assert classify("Holes 10-18 | Kwon v Ruffels") == "multipart"
    assert classify("How to stop slicing your driver") == "lesson"
    assert classify("TaylorMade Qi35 driver review", "gear") == "gear"
    assert classify("Masters highlights", "tour") == "tour"


def test_spoilers_mask_results():
    m = spoilers.mask_title("I BROKE 50 WITH SERGIO GARCIA!!!")
    assert "BROKE" not in m and "50" not in m and "SERGIO" not in m.upper() or "50" not in m
    assert "2&1" not in spoilers.mask_title("Finch beats Rick 2&1 at Kiawah")
    assert "-6" not in spoilers.mask_title("I shot -6 at the Old Course")
    assert spoilers.mask_title("Rick Shiels VS Peter Finch") == "Rick Shiels VS Peter Finch"


def test_handicap_whs():
    base = datetime(2026, 1, 1)
    rounds = [handicap.R(base + timedelta(days=i), 18, 80 + (i % 5), 72.0, 130) for i in range(20)]
    out = handicap.handicap_index(rounds)
    # differentials are 6.9..10.4; lowest 8 average
    diffs = sorted(handicap.differential(80 + (i % 5), 72.0, 130) for i in range(20))[:8]
    assert out["index"] == round(sum(diffs) / 8, 1)
    assert handicap.handicap_index(rounds[:2])["index"] is None
    three = handicap.handicap_index(rounds[:3])
    assert three["index"] == round(min(handicap.differential(80 + i, 72.0, 130) for i in range(3)) - 2.0, 1)
    nines = [handicap.R(base, 9, 40, 36.0, 120), handicap.R(base + timedelta(days=1), 9, 42, 36.0, 124)]
    assert handicap._combine_nines(nines)[0].adjusted_gross == 82


def test_vtt_and_window():
    vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nwelcome back <c>guys</c>\n\n00:00:02.000 --> 00:00:04.000\nwelcome back guys\n\n00:59:00.000 --> 00:59:03.000\nFinch wins two and one\n"
    lines = transcripts.parse_vtt(vtt)
    assert [l for _, l in lines] == ["welcome back guys", "Finch wins two and one"]
    w = transcripts.window(lines, 3600)
    assert "welcome" in w["head"] and "Finch wins" in w["tail"]


def test_importer_helpers():
    saved = datetime(2026, 12, 19)
    assert parse_length("4:38:13") == 16693 and parse_length("45:39") == 2739
    assert parse_ago("11d ago", saved) == saved - timedelta(days=11)
    assert parse_ago("3mo ago", saved) == saved - timedelta(days=90)


def test_people_and_storylines(s):
    finch = Person(name="Peter Finch", aliases=["Finchy"]); rick = Person(name="Rick Shiels", aliases=[])
    s.add_all([finch, rick]); s.flush()
    assert find_people("rick shiels v FINCHY", [finch, rick]) == [finch, rick]
    t0 = datetime(2026, 10, 1)
    for i, ch in enumerate(["Rick Shiels Golf", "Peter Finch Golf", "Rick Shiels Golf"]):
        v = Video(id=f"v{i:010d}", channel_name=ch, title=f"Match {i}", published=t0 + timedelta(days=20 * i), kind="match")
        v.people = [VideoPerson(person_id=finch.id), VideoPerson(person_id=rick.id)]
        s.add(v)
    s.flush()
    c = stitch.storyline_candidates(s)
    assert len(c) == 1 and len(c[0]["videos"]) == 3
    assert stitch.propose_storylines(s) == 1 and stitch.propose_storylines(s) == 0


def test_multipart_grouping(s):
    t0 = datetime(2026, 11, 1)
    s.add_all([
        Video(id="a0000000001", channel_name="Luke Kwon Golf", title="Kwon v Ruffels at Riviera | Part 1", published=t0),
        Video(id="a0000000002", channel_name="Luke Kwon Golf", title="Kwon v Ruffels at Riviera | Part 2", published=t0 + timedelta(days=3)),
        Video(id="a0000000003", channel_name="Luke Kwon Golf", title="Something else Part 1", published=t0 + timedelta(days=4)),
    ])
    s.flush()
    assert stitch.save_multiparts(s) == 1
