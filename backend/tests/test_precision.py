from app.ingest import create, start, ingest
from app.schemas import Create, Frame, Object, Rules
from app.rules import analyze
from app.db import rows
from app.vision import detect
import numpy as np


def test_subsecond_and_structured_replay(db):
    sid = create(db, Create(scenario="manual", start_timestamp="2026-01-01T00:00:00Z"))[
        "session_id"
    ]
    start(db, sid)
    for i, stamp in enumerate(["00Z", "00.5Z", "01Z"]):
        frame = Frame(
            session_id=sid,
            timestamp="2026-01-01T00:00:" + stamp,
            frame_number=i + 1,
            zone_id="Z02",
            description="Car",
            objects=[Object(object_class="vehicle", tag="a")],
        )
        assert ingest(db, frame, analyze=analyze) == ingest(db, frame, analyze=analyze)
    assert [f["frame_number"] for f in rows(db, "frame", sid)] == [1, 2, 3]


def test_detector_contract():
    class Network:
        def setInput(self, blob):
            assert blob.shape == (1, 3, 640, 640)

        def forward(self):
            out = np.zeros((1, 84, 2), np.float32)
            out[0, :4, :] = np.array([[160, 480], [320, 320], [80, 80], [80, 80]])
            out[0, 4, 0] = 0.85
            out[0, 11, 1] = 0.95
            return out

    objects = detect(Network(), np.zeros((320, 640, 3), np.uint8), Rules().confidence)
    assert [o.object_class for o in objects] == ["person", "vehicle"]
    assert objects[1].attributes["type"] == "truck"
    assert objects[0].bounding_box == (0.1875, 0.375, 0.3125, 0.625)
