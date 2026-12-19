from collections import Counter
from datetime import datetime
from .db import rows, get
from .simulator import zones


def search(
    c,
    sid,
    kind="frame",
    q="",
    zone=None,
    object_class=None,
    event_type=None,
    lo=None,
    hi=None,
    limit=50,
    offset=0,
    clock=None,
):
    events = rows(c, "event", sid)
    mapping = {}
    for e in events:
        for key in e["evidence_frame_ids"]:
            mapping.setdefault(key, []).append(e)
    frames = rows(c, "frame", sid, q=q, zone=zone, lo=lo, hi=hi)
    if object_class:
        frames = [
            f
            for f in frames
            if any(o["object_class"] == object_class for o in f["objects"] or [])
        ]
    if clock:
        frames = [f for f in frames if clock[0] <= f["timestamp"][11:16] <= clock[1]]
    if event_type:
        frames = [
            f
            for f in frames
            if any(
                e["event_type"] == event_type for e in mapping.get(f["frame_id"], [])
            )
        ]
    if kind == "frame":
        result = [
            dict(f, event_ids=[e["event_id"] for e in mapping.get(f["frame_id"], [])])
            for f in frames
        ]
    else:
        ids = {f["frame_id"] for f in frames}
        hits = {e["event_id"] for e in rows(c, "event", sid, q=q)} if q else set()
        if q:
            ids.update(
                f["frame_id"]
                for f in search(
                    c,
                    sid,
                    zone=zone,
                    object_class=object_class,
                    lo=lo,
                    hi=hi,
                    limit=None,
                    clock=clock,
                )
                if hits.intersection(f["event_ids"])
            )
        result = [
            e
            for e in events
            if ids.intersection(e["evidence_frame_ids"])
            and (not event_type or e["event_type"] == event_type)
            and (
                not object_class
                or e["object_track_id"]
                in {t["track_id"] for t in rows(c, "track", sid, category=object_class)}
            )
        ]
    return result[offset : offset + limit if limit else None]


def summary(c, sid):
    s = get(c, "session", sid)
    frames = rows(c, "frame", sid)
    tracks = rows(c, "track", sid)
    alerts = rows(c, "alert", sid)
    events = rows(c, "event", sid)
    counts = Counter(o["object_class"] for f in frames for o in f["objects"] or [])
    end = s["end_timestamp"] or (
        frames[-1]["timestamp"] if frames else s["start_timestamp"]
    )
    duration = (
        datetime.fromisoformat(end) - datetime.fromisoformat(s["start_timestamp"])
    ).total_seconds()
    return dict(
        headline=f"{len(frames)} frames · {sum(counts.values())} observations · {len(alerts)} rule alerts",
        duration=duration,
        frames=len(frames),
        objects=counts,
        tracks=len(tracks),
        zones=Counter(f["zone_id"] for f in frames),
        events=Counter(e["event_type"] for e in events),
        severity=Counter(a["severity"] for a in alerts),
        anomalies=sum(a["rule_id"] in ["R05", "R06", "R07"] for a in alerts),
        incidents=alerts,
        first=s["start_timestamp"],
        last=end,
        source=s["processing_mode"],
        session_id=sid,
        open=sum(a["status"] != "resolved" for a in alerts),
        failed=sum(f["processing_status"] == "failed" for f in frames),
    )
