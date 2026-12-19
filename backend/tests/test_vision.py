import cv2, numpy as np, pytest
from app.vision import *
from app.schemas import Rules
from datetime import datetime, UTC


def test_sampling(monkeypatch):
    monkeypatch.delenv("YOLO_ONNX", raising=False)
    path = root / "test.avi"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (64, 64))
    for i in range(15):
        w.write(np.zeros((64, 64, 3), np.uint8))
    w.release()
    frames = list(samples(path, "test", datetime.now(UTC), "Unknown", Rules()))
    assert (
        len(frames) == 2
        and (root / frames[1][1]).exists()
        and frames[0][0].objects == []
    )


def test_corrupt():
    p = root / "bad.mp4"
    p.write_bytes(b"bad")
    with pytest.raises(HTTPException):
        list(samples(p, "bad", datetime.now(UTC), "Unknown", Rules()))
