from datetime import timedelta
from .schemas import DroneTelemetry, Frame, Object

zones = {
    "Z01": "Main Gate",
    "Z02": "Parking Area",
    "Z03": "Warehouse",
    "Z04": "Loading Bay",
    "Z05": "Perimeter Road",
}
paths = {
    "normal": "1122451",
    "gate": "1111111",
    "restricted": "233",
    "anomaly": "5555",
    "midnight": "544",
    "patrol": "11224511111113345",
}
locations = [
    (37.411, -122.071),
    (37.412, -122.072),
    (37.413, -122.071),
    (37.412, -122.070),
    (37.411, -122.069),
]


def generate(s):
    for i, n in enumerate(paths[s.scenario]):
        t = s.start_timestamp + timedelta(seconds=i * s.interval)
        z = "Z0" + n
        a = s.scenario
        fail = a == "anomaly" and i == 2
        lat, lon = locations[int(n) - 1]
        tel = (
            None
            if a == "anomaly" and i in (1, 2)
            else DroneTelemetry(
                session_id=s.session_id,
                timestamp=t,
                latitude=lat,
                longitude=lon,
                altitude_m=42 + i % 5,
                speed_mps=0 if a == "gate" else 4 + i % 4,
                heading_degrees=80 + i * 24,
                battery_percentage=14 if a == "anomaly" else 98 - i,
                gps_quality="good",
                flight_status="hovering" if a == "gate" else "flying",
            )
        )
        objects = []
        desc = "No detected activity"
        if a in ("normal", "patrol") and (i < 3 or a == "normal" and i >= 5):
            desc = "Blue pickup truck " + (
                "approaching"
                if i == 0
                else "entering"
                if i == 1
                else "exiting"
                if i >= 5
                else "parking"
            )
            objects = [
                Object(
                    object_class="vehicle",
                    tag="pickup",
                    attributes={"color": "blue", "type": "pickup truck"},
                )
            ]
        elif a != "anomaly" and (
            a not in ("normal", "patrol") or i in (3, 4) or 6 <= i <= 14
        ):
            desc = "Person " + ("standing" if n == "1" else "walking")
            objects = [
                Object(
                    object_class="person",
                    tag="visitor" if a == "patrol" and i >= 6 else "worker",
                )
            ]
        yield (
            tel,
            Frame(
                session_id=s.session_id,
                timestamp=t,
                frame_number=i + 1,
                zone_id=z,
                description="Input decoding failed"
                if fail
                else desc + " · " + zones[z],
                objects=objects,
                processing_status="failed" if fail else "processed",
            ),
        )
