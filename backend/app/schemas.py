from datetime import datetime, UTC
from enum import StrEnum
from typing import Literal, Annotated
from uuid import uuid4
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AwareDatetime,
    field_validator,
    AfterValidator,
)


def uid():
    return uuid4().hex[:16]


def ident():
    return Field(default_factory=uid)


Time = Annotated[AwareDatetime, AfterValidator(lambda t: t.astimezone(UTC))]
Score = Annotated[float, Field(ge=0, le=1)]
Zone = Literal["Z01", "Z02", "Z03", "Z04", "Z05", "Unknown"]
Kind = Literal["person", "vehicle"]
Scenario = Literal[
    "normal", "gate", "restricted", "anomaly", "midnight", "patrol", "manual"
]
Mode = StrEnum("Mode", "simulation video")
State = StrEnum("State", "ready active completed")
Status = StrEnum("Status", "open acknowledged resolved")
Severity = StrEnum("Severity", "info low medium high critical")
Event = StrEnum(
    "Event",
    "person_detected vehicle_detected vehicle_repeated person_loitering restricted_zone_entry night_time_activity drone_low_battery telemetry_anomaly processing_failure session_completed",
)


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )


class Rules(Model):
    loiter_seconds: int = Field(60, ge=1, le=86400)
    battery: int = Field(20, ge=1, le=100)
    tolerance: int = Field(5, ge=0, le=300)
    max_gap: int = Field(35, ge=1, le=600)
    max_speed: int = Field(30, ge=1)
    max_altitude: int = Field(120, ge=1)
    restricted: list[Zone] = ["Z03"]
    monitored: list[Zone] = ["Z01"]
    night_start: int = Field(22, ge=0, le=23)
    night_end: int = Field(6, ge=0, le=23)
    night_objects: list[Kind] = ["person", "vehicle"]
    sample_seconds: float = Field(2, ge=0.5, le=300)
    confidence: Score = 0.45


class Create(Model):
    scenario: Scenario = "patrol"
    drone_id: str = Field("AG-01", min_length=1, max_length=32)
    start_timestamp: Time | None = None
    interval: int = Field(15, ge=1, le=300)


class MonitoringSession(Create):
    session_id: str = ident()
    property_id: str = "Northstar Industrial Estate"
    start_timestamp: Time
    end_timestamp: Time | None = None
    status: State = State.ready
    processing_mode: Mode = Mode.simulation
    metadata: dict = {}


class Input(Model):
    session_id: str
    timestamp: Time


class DroneTelemetry(Input):
    telemetry_id: str = ident()
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    altitude_m: float = Field(ge=0)
    speed_mps: float = Field(ge=0)
    heading_degrees: float
    battery_percentage: float = Field(ge=0, le=100)
    gps_quality: Literal["good", "weak", "lost"] = "good"
    flight_status: Literal["flying", "hovering", "docked", "returning"] = "flying"

    @field_validator("heading_degrees")
    @classmethod
    def normalize(cls, v):
        return v % 360


class Object(Model):
    object_class: Kind
    confidence: Score = 1
    bounding_box: tuple[Score, Score, Score, Score] | None = None
    attributes: dict[str, str] = {}
    tag: str | None = None


class Frame(Input):
    frame_number: int = Field(ge=1)
    zone_id: Zone
    description: str = Field(min_length=1, max_length=2048)
    objects: list[Object] | None = Field(None, max_length=100)
    processing_status: Literal["processed", "failed"] = "processed"


class FrameRecord(Frame):
    frame_id: str = ident()
    source: Mode = Mode.simulation
    media_path: str | None = None
    telemetry_reference: str | None = None


class DetectedObject(Object):
    detection_id: str = ident()
    frame_id: str
    object_track_id: str
    detection_source: str


class ObjectTrack(Model):
    track_id: str = ident()
    session_id: str
    object_class: Kind
    first_seen: Time
    last_seen: Time
    associated_frame_ids: list[str] = []
    estimated_attributes: dict = {}
    tracking_confidence: Score
    tag: str | None = None
    box: list[float] | None = None
    zone_id: Zone
    zone_since: Time
    zone_frames: list[str] = []


class SecurityEvent(Model):
    event_id: str = ident()
    session_id: str
    event_type: Event
    object_track_id: str | None = None
    zone_id: Zone
    start_timestamp: Time
    end_timestamp: Time
    confidence: Score | None = None
    severity: Severity = Severity.info
    evidence_frame_ids: list[str]
    source: str
    description: str
    status: Status = Status.open


class SecurityAlert(Input):
    alert_id: str = ident()
    event_id: str
    rule_id: str
    title: str
    description: str
    severity: Severity
    evidence_frame_ids: list[str]
    recommended_action: str
    status: Status = Status.open


class Question(Model):
    session_id: str
    user_question: str = Field(min_length=1, max_length=500)


class AgentQuery(Question):
    query_id: str = ident()
    selected_tools: list[str]
    retrieved_evidence: dict
    generated_response: str
    created_at: Time = Field(default_factory=lambda: datetime.now(UTC))
    filters: dict = {}
    planner: str = "local"
