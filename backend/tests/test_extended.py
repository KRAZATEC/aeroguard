from test_api import api
import cv2
import numpy as np
from app.db import root
from app import provider
from app.agent import Plan
import httpx


def test_video_roundtrip(api, monkeypatch):
    monkeypatch.delenv("YOLO_ONNX", raising=False)
    path = root / "demo.avi"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (96, 64))
    for i in range(16):
        w.write(np.full((64, 96, 3), i * 10, np.uint8))
    w.release()
    r = api.post(
        "videos",
        files={"file": ("../../clip.avi", path.read_bytes(), "video/x-msvideo")},
    )
    assert r.status_code == 201
    s = r.json()
    assert s["status"] == "completed" and s["processing_mode"] == "video"
    assert api.get("media/" + s["metadata"]["video"]).content == path.read_bytes()
    frames = api.get("frames?session_id=" + s["session_id"]).json()
    assert len(frames) == 2 and frames[1]["zone_id"] == "Unknown"
    assert api.get("media/" + frames[0]["media_path"]).content.startswith(b"\xff\xd8")
    assert not frames[0]["objects"]


def test_nearest_and_time_range(api):
    sid = api.post(
        "sessions",
        json={"scenario": "manual", "start_timestamp": "2026-01-01T09:00:00Z"},
    ).json()["session_id"]
    api.post("sessions/" + sid + "/start")
    for sec in ("00", "04"):
        t = api.post(
            "telemetry",
            json=dict(
                timestamp="2026-01-01T09:00:" + sec + "Z",
                session_id=sid,
                latitude=10,
                longitude=-5,
                altitude_m=32,
                speed_mps=0,
                heading_degrees=-30,
                battery_percentage=80,
            ),
        ).json()
    assert t["heading_degrees"] == 330
    for i, sec in enumerate(("03", "10")):
        f = api.post(
            "frames",
            json=dict(
                session_id=sid,
                frame_number=i + 1,
                zone_id="Z01",
                timestamp="2026-01-01T09:00:" + sec + "Z",
                description="Blue pickup truck",
            ),
        ).json()
        assert f["telemetry_reference"] == (t["telemetry_id"] if not i else None)
    url = (
        "frames?session_id="
        + sid
        + "&start=2026-01-01T09:00:04Z&end=2026-01-01T09:01:00Z&q=truck"
    )
    assert [x["frame_number"] for x in api.get(url).json()] == [2]


def test_rate_limit_and_invalid_tool(monkeypatch):
    for k, v in [
        ("AI_ENDPOINT", "https://example.invalid"),
        ("AI_MODEL", "test"),
        ("AI_KEY", "test"),
    ]:
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(provider.time, "sleep", lambda n: None)
    calls = []

    def post(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            return httpx.Response(429)
        return httpx.Response(
            200,
            request=httpx.Request("POST", args[0]),
            json={"choices": [{"message": {"content": '{"tool":"delete"}'}}]},
        )

    monkeypatch.setattr(httpx, "post", post)
    assert provider.call(Plan, "plan.txt", "test") is None and len(calls) == 3
