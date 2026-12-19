from fastapi.testclient import TestClient
import main
import pytest


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(main, "key", "")
    with TestClient(main.app, base_url="http://testserver/api/v1/") as client:
        yield client


def test_mission(api):
    assert api.get("health").json()["storage"]
    sid = api.post("sessions", json={"scenario": "gate"}).json()["session_id"]
    api.post("sessions/" + sid + "/start")
    url = "frames?session_id=" + sid
    assert len(api.get(url + "&object_class=person&zone=Z01&limit=3").json()) == 3
    frames = api.get(url + "&timestamp=2026-06-18T10:00:15Z").json()
    assert len(frames) == 1
    assert len(api.get("frames/" + frames[0]["frame_id"]).json()["surrounding"]) == 4
    a = api.get("alerts?session_id=" + sid).json()[0]
    assert (
        api.patch("alerts/" + a["alert_id"], json={"status": "resolved"}).json()[
            "status"
        ]
        == "resolved"
    )
    assert api.post("sessions/" + sid + "/stop").json()["status"] == "completed"
    assert api.get("analytics/summary?session_id=" + sid).json()["open"] == 0


def test_upload_rejection(api):
    assert (
        api.post(
            "videos", files={"file": ("../x.exe", b"test", "text/plain")}
        ).status_code
        == 415
    )
    assert (
        api.post(
            "videos", files={"file": ("../x.mp4", b"test", "video/mp4")}
        ).status_code
        == 422
    )
    assert api.get("media/estate.db").status_code == 404


def test_auth(api, monkeypatch):
    monkeypatch.setattr(main, "key", "secret")
    assert api.get("settings").status_code == 401
    assert api.get("settings", headers={"Authorization": "Bearer secret"}).is_success
