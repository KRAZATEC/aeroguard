from app.ingest import *
from app.schemas import Create, DroneTelemetry, Frame
import pytest


def test_simulation(db):
    sid = create(db, Create(scenario="anomaly"))["session_id"]
    start(db, sid)
    frames = rows(db, "frame", sid)
    assert (
        len(frames) == 4
        and frames[0]["telemetry_reference"]
        and not frames[1]["telemetry_reference"]
    )
    assert stop(db, sid)["status"] == "completed"


def test_coordinates():
    with pytest.raises(ValueError):
        DroneTelemetry(
            session_id="a",
            timestamp=datetime.now(UTC),
            latitude=91,
            longitude=0,
            altitude_m=1,
            speed_mps=1,
            heading_degrees=360,
            battery_percentage=100,
        )
