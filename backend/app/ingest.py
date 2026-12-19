from datetime import datetime, UTC
from fastapi import HTTPException
from .schemas import MonitoringSession, Rules, FrameRecord, State, Mode, uid
from .db import rows, get, put
from .simulator import generate


def config(c):
    return Rules(**next(iter(rows(c, "settings")), {}))


def create(c, data, mode=Mode.simulation):
    base = data.model_dump(exclude_none=True)
    base.setdefault(
        "start_timestamp",
        datetime(2026, 6, 18, 0 if data.scenario == "midnight" else 10, tzinfo=UTC)
        if data.scenario != "manual"
        else datetime.now(UTC),
    )
    s = MonitoringSession(
        **base, processing_mode=mode, metadata={"rules": config(c).model_dump()}
    )
    return put(c, "session", s)


def active(c, sid, t):
    s = MonitoringSession(**get(c, "session", sid))
    if s.status != "active" or t < s.start_timestamp:
        raise HTTPException(
            409, "Requires active session and timestamp at or after start"
        )
    return s


def telemetry(c, t):
    active(c, t.session_id, t.timestamp)
    stamp = t.model_dump(mode="json")["timestamp"]
    old = rows(c, "telemetry", t.session_id, lo=stamp, hi=stamp)
    if old:
        t.telemetry_id = old[0]["telemetry_id"]
        if old[0] != t.model_dump(mode="json"):
            raise HTTPException(409, "Conflicting telemetry")
        return old[0]
    t.telemetry_id = uid()
    return put(c, "telemetry", t)


def ingest(c, f, media=None, analyze=None):
    sid = f.session_id
    s = MonitoringSession(**get(c, "session", sid))
    old = c.exec_driver_sql(
        "SELECT id FROM records WHERE kind='frame' AND sid=? AND json_extract(body,'$.frame_number')=?",
        (sid, f.frame_number),
    ).scalar()
    if old:
        d = get(c, "frame", old)
        if any(
            d[k] != v for k, v in f.model_dump(mode="json").items() if v is not None
        ):
            raise HTTPException(409, "Conflicting frame")
        return d
    active(c, sid, f.timestamp)
    last = rows(c, "frame", sid, limit=1, reverse=True)
    if last and (
        f.frame_number <= last[0]["frame_number"]
        or f.timestamp < datetime.fromisoformat(last[0]["timestamp"])
    ):
        raise HTTPException(409, "Frames must arrive in order")
    r = Rules(**s.metadata["rules"])
    candidates = [t for t in rows(c, "telemetry", sid) if t["gps_quality"] != "lost"]

    def delta(t):
        return abs(
            (datetime.fromisoformat(t["timestamp"]) - f.timestamp).total_seconds()
        )

    near = min(candidates, key=delta, default=None)
    if near and delta(near) > r.tolerance:
        near = None
    record = FrameRecord(
        **f.model_dump(),
        media_path=media,
        source=s.processing_mode,
        telemetry_reference=near and near["telemetry_id"],
    )
    if analyze:
        analyze(c, record, near, r)
    return put(c, "frame", record)


def start(c, sid, analyze=None):
    s = MonitoringSession(**get(c, "session", sid))
    if s.status != "ready":
        return get(c, "session", sid)
    s.status = State.active
    result = put(c, "session", s)
    if s.scenario != "manual":
        for t, f in generate(s):
            if t:
                telemetry(c, t)
            ingest(c, f, analyze=analyze)
    return result


def stop(c, sid):
    s = MonitoringSession(**get(c, "session", sid))
    if s.status == "completed":
        return get(c, "session", sid)
    if s.status != "active":
        raise HTTPException(409, "Start session first")
    last = rows(c, "frame", sid, limit=1, reverse=True)
    s.status = State.completed
    s.end_timestamp = (
        datetime.fromisoformat(last[0]["timestamp"]) if last else s.start_timestamp
    )
    if last:
        from .schemas import SecurityEvent

        put(
            c,
            "event",
            SecurityEvent(
                session_id=sid,
                event_type="session_completed",
                zone_id=last[0]["zone_id"],
                start_timestamp=s.end_timestamp,
                end_timestamp=s.end_timestamp,
                evidence_frame_ids=[last[0]["frame_id"]],
                source="system",
                description="Monitoring completed",
            ),
        )
    return put(c, "session", s)
