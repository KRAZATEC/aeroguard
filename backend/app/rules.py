from .db import rows, get, put
from .tracking import track
from .schemas import SecurityAlert, SecurityEvent

catalog = {
    "R01": ("person_loitering", "high", "Review the sequence and check gate access."),
    "R02": (
        "restricted_zone_entry",
        "critical",
        "Verify access permission with site staff.",
    ),
    "R03": ("night_time_activity", "medium", "Check the shift schedule."),
    "R04": (
        "vehicle_repeated",
        "low",
        "Compare the sightings before identifying a vehicle.",
    ),
    "R05": (
        "drone_low_battery",
        "high",
        "Check remaining flight time and return procedure.",
    ),
    "R06": (
        "telemetry_anomaly",
        "medium",
        "Verify the telemetry link and sensor readings.",
    ),
    "R07": (
        "processing_failure",
        "medium",
        "Inspect the original input and decoder logs.",
    ),
}


def analyze(c, f, tel, r):
    tracks = track(c, f, tel, r)
    sid = f.session_id
    previous = rows(c, "frame", sid, limit=1, reverse=True)
    alerts = rows(c, "alert", sid, reverse=True)

    def fire(rule, reason, t=None, ids=None):
        kind, level, action = catalog[rule]
        tid = t and t.track_id
        evidence = ids or [f.frame_id]
        for old in alerts:
            if old["rule_id"] != rule:
                continue
            e = SecurityEvent(**get(c, "event", old["event_id"]))
            if tid != e.object_track_id:
                continue
            if rule != "R04" and (
                not previous
                or e.evidence_frame_ids[-1] != previous[0]["frame_id"]
                or (tid and e.zone_id != f.zone_id)
            ):
                continue
            e.end_timestamp = f.timestamp
            e.evidence_frame_ids.append(f.frame_id)
            e.description = reason
            put(c, "event", e)
            a = SecurityAlert(**old)
            a.description = reason
            a.evidence_frame_ids = e.evidence_frame_ids
            put(c, "alert", a)
            return
        e = SecurityEvent(
            session_id=sid,
            event_type=kind,
            object_track_id=tid,
            zone_id=f.zone_id,
            start_timestamp=f.timestamp,
            end_timestamp=f.timestamp,
            confidence=t.tracking_confidence if t else None,
            severity=level,
            evidence_frame_ids=evidence,
            source="rule",
            description=reason,
        )
        put(c, "event", e)
        put(
            c,
            "alert",
            SecurityAlert(
                session_id=sid,
                event_id=e.event_id,
                rule_id=rule,
                title=kind.replace("_", " ").capitalize(),
                description=reason,
                severity=level,
                timestamp=f.timestamp,
                evidence_frame_ids=evidence,
                recommended_action=action,
            ),
        )

    hour = f.timestamp.hour
    night = (hour - r.night_start) % 24 < (r.night_end - r.night_start) % 24
    for t in tracks:
        elapsed = int((f.timestamp - t.zone_since).total_seconds())
        if (
            t.object_class == "person"
            and f.zone_id in r.monitored
            and elapsed > r.loiter_seconds
        ):
            fire(
                "R01",
                f"Person observed across {elapsed}s in {f.zone_id}, above {r.loiter_seconds}s. Continuous presence is inferred.",
                t,
                t.zone_frames,
            )
        if f.zone_id != "Unknown" and f.zone_id in r.restricted:
            fire(
                "R02",
                f"{t.object_class.title()} observed in restricted {f.zone_id}. Authorization unknown.",
                t,
            )
        if night and t.object_class in r.night_objects:
            fire(
                "R03",
                f"{t.object_class.title()} during {r.night_start:02}:00–{r.night_end:02}:00 UTC in {f.zone_id}.",
                t,
            )
        if t.object_class == "vehicle" and len(t.associated_frame_ids) > 1:
            fire(
                "R04",
                f"{len(t.associated_frame_ids)} linked vehicle sightings. Identity unconfirmed.",
                t,
                t.associated_frame_ids,
            )
    if not tel:
        fire("R06", f"No usable telemetry within {r.tolerance}s.")
    else:
        if tel["battery_percentage"] < r.battery:
            fire("R05", f"Battery {tel['battery_percentage']:g}% below {r.battery}%.")
        if (
            tel["speed_mps"] > r.max_speed
            or tel["altitude_m"] > r.max_altitude
            or tel["gps_quality"] != "good"
        ):
            fire(
                "R06",
                f"Outside operating limits or weak GPS. {tel['speed_mps']} m/s, {tel['altitude_m']} m, GPS {tel['gps_quality']}.",
            )
    if f.processing_status == "failed":
        fire("R07", "Frame processing failed. Visual content unavailable.")
