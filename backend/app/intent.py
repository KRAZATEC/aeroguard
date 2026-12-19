"""Small CPU-only nearest-example classifier for the public demo."""

from collections import Counter
from math import log, sqrt
import re

training = {
    "get_session_summary": [
        "summarize the entire monitoring session",
        "give me an overview",
        "mission report",
        "recap this patrol",
        "brief me on the shift",
        "give me a rundown",
        "overall situation",
    ],
    "get_incident_evidence": [
        "why was the highest severity alert generated",
        "explain this incident",
        "show supporting evidence",
        "what triggered the warning",
        "most serious risk",
        "what caused the alarm",
        "most dangerous incident",
    ],
    "get_alerts": [
        "which incidents occurred after midnight",
        "list security alerts",
        "any warnings",
        "show alarms",
        "any security risks",
        "what incidents were reported",
    ],
    "get_object_history": [
        "how many vehicles were detected",
        "how many of those",
        "show track history",
        "how long did it stay",
        "when did it arrive",
        "count distinct vehicles",
        "trace its movements",
        "number of cars",
    ],
    "search_frames": [
        "show all blue pickup observations",
        "find footage",
        "show images of a vehicle",
        "show sightings",
        "any person detected",
        "find red cars",
        "show all the trucks",
    ],
    "get_telemetry": [
        "current drone battery",
        "what was its altitude",
        "how fast was it flying",
        "where is the aircraft",
        "flight readings",
        "gps signal",
        "remaining charge",
        "flight speed",
    ],
    "get_zone_activity": [
        "activity at the warehouse",
        "what happened at the main gate",
        "loading bay activity",
        "who was in the parking area",
        "perimeter road activity",
        "what happened there",
    ],
    "search_events": [
        "show events",
        "display event log",
        "what happened",
        "recent actions",
        "timeline of events",
        "list detections",
        "what was recorded",
    ],
}


def features(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    tokens = [
        w
        for w in words
        if w
        not in {
            "the",
            "was",
            "a",
            "an",
            "did",
            "me",
            "to",
            "in",
            "on",
            "is",
            "of",
            "at",
            "were",
            "it",
            "and",
        }
    ]
    return Counter(
        tokens + ["#" + w[i : i + 3] for w in tokens for i in range(len(w) - 2)]
    )


samples = [(label, features(s)) for label, phrases in training.items() for s in phrases]
freq = Counter(k for _, x in samples for k in x)


def vector(x):
    weights = {
        k: (1 + log(v))
        * (log((len(samples) + 1) / (freq[k] + 1)) + 1)
        * (0.35 if k.startswith("#") else 1)
        for k, v in x.items()
    }
    length = sqrt(sum(v * v for v in weights.values())) or 1
    return {k: v / length for k, v in weights.items()}


index = [(label, vector(x)) for label, x in samples]


def classify(text):
    query = vector(features(text))
    score, label = max(
        (sum(v * query.get(k, 0) for k, v in row.items()), label)
        for label, row in index
    )
    return label if score >= 0.52 else None
