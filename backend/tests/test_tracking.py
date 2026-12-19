from app.tracking import track, extract, overlap
from app.ingest import create, start, rows, ingest
from app.schemas import Create, Frame


def test_tracking(db):
    sid = create(db, Create(scenario="normal"))["session_id"]
    start(db, sid, track)
    assert len(rows(db, "frame", sid, q="blue truck")) == 5
    assert len(rows(db, "track", sid, category="vehicle")) == 2
    assert len(rows(db, "event", sid, category="vehicle_detected")) == 5


def test_extract():
    assert extract("Blue pickup truck entering")[0].attributes["color"] == "blue"
    assert not extract("No person seen")
    assert overlap([0, 0, 1, 1], [0, 0, 0.5, 1]) == 0.5


def test_duplicate(db):
    s = create(db, Create(scenario="manual"))
    start(db, s["session_id"])
    f = Frame(
        session_id=s["session_id"],
        timestamp=s["start_timestamp"],
        frame_number=1,
        description="Person",
        zone_id="Z01",
    )
    assert ingest(db, f, analyze=track) == ingest(db, f, analyze=track)
    assert len(rows(db, "event", s["session_id"])) == 1
