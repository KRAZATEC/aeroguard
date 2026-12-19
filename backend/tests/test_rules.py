import pytest
from app.ingest import create, start, rows, put
from app.schemas import Create, Rules
from app.rules import analyze


@pytest.mark.parametrize(
    "scenario,expected",
    [
        ("gate", ["R01"]),
        ("normal", ["R04", "R04"]),
        ("anomaly", ["R05", "R06", "R07", "R05"]),
        ("restricted", ["R02"]),
        ("midnight", ["R03", "R03"]),
    ],
)
def test_rules(db, scenario, expected):
    sid = create(db, Create(scenario=scenario))["session_id"]
    start(db, sid, analyze)
    alerts = rows(db, "alert", sid)
    assert [a["rule_id"] for a in alerts] == expected
    if scenario == "gate":
        assert len(alerts[0]["evidence_frame_ids"]) == 7


def test_boundary(db):
    put(db, "settings", Rules(loiter_seconds=90))
    sid = create(db, Create(scenario="gate"))["session_id"]
    start(db, sid, analyze)
    assert not rows(db, "alert", sid)
