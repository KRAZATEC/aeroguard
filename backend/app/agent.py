import re
from typing import Literal
from .schemas import AgentQuery, Model, Kind, Zone
from .memory import search, summary, zones
from .db import rows, put, get
from . import provider
from .intent import classify


class Plan(Model):
    tool: Literal[
        "search_frames",
        "search_events",
        "get_object_history",
        "get_telemetry",
        "get_alerts",
        "get_incident_evidence",
        "get_session_summary",
        "get_zone_activity",
    ]
    zone: Zone | None = None
    object_class: Kind | None = None
    q: Literal[
        "blue", "truck", "pickup", "blue pickup", "red", "white", "black", ""
    ] = ""


def local(text):
    zone = next(
        (
            k
            for k, v in zones.items()
            if k.lower() in text or v.lower().split()[0 if k != "Z01" else 1] in text
        ),
        None,
    )
    vehicle = re.search(r"\b(vehicles?|cars?|trucks?|pickup|vans?|bus)\b", text)
    person = re.search(r"\b(persons?|people|pedestrians?|employees?)\b", text)
    kind = "vehicle" if vehicle else "person" if person else None
    tool = next(
        (
            name
            for pattern, name in [
                ("summar|report|overview", "get_session_summary"),
                ("highest|why|evidence|explain", "get_incident_evidence"),
                ("battery|gps|telemetry|altitude|speed", "get_telemetry"),
                ("alert|incident|midnight", "get_alerts"),
                ("history|track|when|how many", "get_object_history"),
                ("events?|happened", "search_events"),
            ]
            if re.search(pattern, text)
        ),
        "get_zone_activity" if zone else "search_frames",
    )
    keywords = re.findall(
        r"\b(blue|black|red|white|green|pickup|truck|car|van|bus|yellow|purple|orange|silver|bicycle|dog|drone|motorcycle)s?\b",
        text,
    )
    return dict(tool=tool, zone=zone, object_class=kind, q=" ".join(keywords))


def ask(c, question):
    sid = question.session_id
    get(c, "session", sid)
    text = question.user_question.lower()
    prior = rows(c, "query", sid, reverse=True, limit=1)
    plan = provider.call(Plan, "plan.txt", question.user_question)
    p = local(text)
    # Model suggestions can route requests but cannot supply ungrounded filters.
    predicted = classify(text)
    if p["tool"] in ("search_frames", "get_zone_activity", "search_events"):
        if plan and (not predicted or plan.tool == predicted):
            p["tool"] = plan.tool
        elif predicted:
            p["tool"] = predicted
    tool = p.pop("tool")
    if tool == "get_telemetry" and p["q"] == "drone":
        p["q"] = ""
    times = re.findall(r"\b(?:[01]\d|2[0-3]):[0-5]\d\b", text)
    if "midnight" in text:
        p["clock"] = ["00:00", "05:59"]
    elif times:
        p["clock"] = [
            times[0] if "before" not in text else "00:00",
            times[-1]
            if len(times) > 1 or "before" in text
            else "23:59"
            if "after" in text
            else times[0],
        ]
    follow = re.search(
        r"\b(it|they|those|there|them|that|its|same|these|and|what about|how long)\b",
        text,
    )
    if (
        prior
        and follow
        and tool != "get_session_summary"
        and not (len(times) > 1 and "between" in text)
    ):
        for k, v in prior[0]["filters"].items():
            if not p.get(k) and not (k == "q" and local(text)["object_class"]):
                p[k] = v
    fs = search(c, sid, **p, limit=None)
    ids = {f["frame_id"] for f in fs}
    events = [
        e for e in rows(c, "event", sid) if ids.intersection(e["evidence_frame_ids"])
    ]
    tracks = [
        t
        for t in rows(c, "track", sid)
        if ids.intersection(t["associated_frame_ids"])
        and (not p["object_class"] or t["object_class"] == p["object_class"])
    ]
    answer = ""
    if tool == "get_session_summary":
        s = summary(c, sid)
        answer = (
            f"{s['headline']} over {s['duration']:g}s. {s['tracks']} estimated tracks. {s['anomalies']} operational alerts. Zones by frame count: "
            + ", ".join(f"{zones.get(k, k)} {v}" for k, v in s["zones"].items())
        )
        if s["incidents"]:
            answer += "\n" + "\n".join(
                a["timestamp"][11:19] + " " + a["title"] for a in s["incidents"][:8]
            )
        fs = rows(c, "frame", sid)
        events = rows(c, "event", sid)
    elif tool in ("get_alerts", "get_incident_evidence"):
        alerts = [
            a
            for a in rows(c, "alert", sid)
            if ids.intersection(a["evidence_frame_ids"])
            and (
                not re.search("[0-9a-f]{16}", text)
                or a["alert_id"] in text
                or a["event_id"] in text
            )
        ]
        if tool == "get_incident_evidence":
            alerts = sorted(
                alerts,
                key=lambda a: ["critical", "high", "medium", "low", "info"].index(
                    a["severity"]
                ),
            )[:1]
        events = [get(c, "event", a["event_id"]) for a in alerts]
        fs = [
            f
            for f in fs
            if any(f["frame_id"] in a["evidence_frame_ids"] for a in alerts)
        ]
        answer = "\n".join(
            f"{a['timestamp'][11:19]} {a['rule_id']} · {a['description']}"
            for a in alerts[:10]
        )
    elif tool == "get_telemetry":
        refs = {f["telemetry_reference"] for f in fs}
        ts = [t for t in rows(c, "telemetry", sid) if t["telemetry_id"] in refs]
        if ts:
            t = ts[-1]
            answer = f"Last associated reading at {t['timestamp'][11:19]} UTC · {t['battery_percentage']:g}% battery · {t['altitude_m']:g} m · {t['speed_mps']:g} m/s · {t['latitude']}, {t['longitude']}"
            fs = [f for f in fs if f["telemetry_reference"] == t["telemetry_id"]]
            events = []
    elif tool == "get_object_history" or "how long" in text:
        tracks = [
            t
            for t in tracks
            if not re.search("[0-9a-f]{16}", text) or t["track_id"] in text
        ]
        if tracks:
            answer = (
                f"{len(tracks)} estimated tracks, {sum(len(ids.intersection(t['associated_frame_ids'])) for t in tracks)} linked observations. Identity uncertain. Session spans:\n"
                + "\n".join(
                    f"{t['object_class']} {t['track_id']} · {t['first_seen'][11:19]}–{t['last_seen'][11:19]} UTC"
                    for t in tracks[:6]
                )
            )
            fs = [
                f
                for f in fs
                if any(f["frame_id"] in t["associated_frame_ids"] for t in tracks)
            ]
            events = [
                e
                for e in events
                if any(t["track_id"] == e["object_track_id"] for t in tracks)
            ]
    elif not any(p.values()) and not re.search(
        "activity|frames|events|happened|observations", text
    ):
        answer = "Please specify a zone, object, incident or time range."
        fs = []
        events = []
    elif fs:
        answer = (
            f"{len(fs)} matching frames · {len(events)} related events.\n"
            + "\n".join(
                f"{f['timestamp'][11:19]} {f['zone_id']} · "
                + (
                    ", ".join(
                        " ".join([*o["attributes"].values(), o["object_class"]])
                        for o in f["objects"] or []
                    )
                    or "No object record"
                )
                for f in fs[:8]
            )
        )
        if tool in ("search_events", "get_zone_activity"):
            findings = [e for e in events if e["source"] == "rule"]
            if findings:
                answer += "\nRule findings · " + " · ".join(
                    dict.fromkeys(e["event_type"].replace("_", " ") for e in findings)
                )
    if not answer:
        answer = "No matching records were found."
        fs = []
        events = []
    refs = {
        "frames": [f["frame_id"] for f in fs[:10]],
        "events": [e["event_id"] for e in events[:10]],
    }
    if fs:
        answer += (
            "\n"
            + ("Simulation" if fs[0]["source"] == "simulation" else "Sampled video")
            + " · UTC · Intent unknown. "
            + " ".join(v[0] for v in refs.values() if v)
        )
    return put(
        c,
        "query",
        AgentQuery(
            **question.model_dump(),
            selected_tools=[tool],
            retrieved_evidence=refs,
            generated_response=answer,
            filters=p,
            planner=(
                "Ollama + validation"
                if provider.local_endpoint()
                else "hosted + validation"
            )
            if plan
            else ("TF-IDF" if predicted and not provider.enabled() else "local"),
        ),
    )
