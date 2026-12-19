import main
from fastapi.testclient import TestClient
from app.intent import classify


def test_isolation(monkeypatch):
    monkeypatch.setattr(main, "demo", True)
    monkeypatch.setattr(main, "key", "")
    with TestClient(main.app, base_url="http://testserver/api/v1/") as api:
        assert api.get("sessions").status_code == 400
        api.headers["x-demo-session"] = "a" * 32
        sid = api.post("sessions", json={"scenario": "gate"}).json()["session_id"]
        assert api.post(f"sessions/{sid}/start").status_code == 200
        assert len(api.get(f"alerts?session_id={sid}").json()) == 1
        api.headers["x-demo-session"] = "b" * 32
        assert api.get(f"sessions/{sid}").status_code == 404
        assert api.get(f"alerts?session_id={sid}").json() == []
        assert api.get(f"media/{sid}.mp4").status_code == 404


def test_classifier():
    assert classify("Give me a rundown") == "get_session_summary"
    assert classify("remaining charge") == "get_telemetry"
    assert classify("what triggered the warning") == "get_incident_evidence"
