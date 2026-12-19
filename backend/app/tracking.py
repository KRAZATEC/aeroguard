import re
from .schemas import Object, ObjectTrack, DetectedObject, SecurityEvent
from .db import rows, put


def overlap(a, b):
    if not a or not b:
        return 0
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    return inter / max(1e-8, area(a) + area(b) - inter)


def extract(text):
    text = text.lower()
    if re.search(r"\b(no|without|none|absent)\b", text):
        return []
    result = []
    if re.search(r"\b(person|people|pedestrian|employee)\b", text):
        result.append(Object(object_class="person"))
    match = re.search(r"\b(pickup truck|truck|car|vehicle|van|bus|pickup)\b", text)
    if match:
        attrs = {"type": match[0]}
        color = re.search(r"\b(white|blue|red|black|green|grey)\b", text)
        if color:
            attrs["color"] = color[0]
        result.append(Object(object_class="vehicle", attributes=attrs))
    return result


def track(c, f, tel, r):
    if f.processing_status == "failed":
        return []
    if f.objects is None:
        f.objects = extract(f.description)
    available = [ObjectTrack(**d) for d in rows(c, "track", f.session_id)]
    result = []
    for obj in f.objects:

        def score(t):
            if (
                t.object_class != obj.object_class
                or (f.timestamp - t.last_seen).total_seconds() > r.max_gap
            ):
                return 0
            if obj.tag:
                return 0.99 if t.tag == obj.tag else 0
            if t.tag or t.zone_id != f.zone_id:
                return 0
            return overlap(t.box, obj.bounding_box)

        best = max(available, key=score, default=None)
        if best and score(best) >= 0.35:
            available.remove(best)
            t = best
            t.tracking_confidence = min(t.tracking_confidence, score(t))
            if t.zone_id != f.zone_id:
                t.zone_since = f.timestamp
                t.zone_frames = []
                t.zone_id = f.zone_id
        else:
            t = ObjectTrack(
                session_id=f.session_id,
                object_class=obj.object_class,
                first_seen=f.timestamp,
                last_seen=f.timestamp,
                zone_id=f.zone_id,
                zone_since=f.timestamp,
                tag=obj.tag,
                tracking_confidence=0.99 if obj.tag else obj.confidence,
            )
        t.box = list(obj.bounding_box) if obj.bounding_box else None
        t.estimated_attributes.update(obj.attributes)
        t.last_seen = f.timestamp
        t.associated_frame_ids.append(f.frame_id)
        t.zone_frames.append(f.frame_id)
        put(c, "track", t)
        put(
            c,
            "detection",
            DetectedObject(
                **obj.model_dump(),
                object_track_id=t.track_id,
                frame_id=f.frame_id,
                detection_source="yolo" if f.source == "video" else "simulation",
            ),
        )
        put(
            c,
            "event",
            SecurityEvent(
                session_id=f.session_id,
                event_type=obj.object_class + "_detected",
                object_track_id=t.track_id,
                zone_id=f.zone_id,
                start_timestamp=f.timestamp,
                end_timestamp=f.timestamp,
                confidence=obj.confidence,
                evidence_frame_ids=[f.frame_id],
                source=f.source,
                description=f.description,
            ),
        )
        result.append(t)
    return result
