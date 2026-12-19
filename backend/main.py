import os, time, secrets, re
from pathlib import Path
from contextlib import asynccontextmanager
from collections import defaultdict, deque
from fastapi import (
    FastAPI,
    APIRouter,
    Depends,
    Request,
    HTTPException,
    Query,
    UploadFile,
)
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as HTTPError
from app import db, ingest, agent, provider, vision, memory
from app.schemas import *
from app.rules import analyze
from app.simulator import zones, paths
from app.demo import visitor_engine
from threading import BoundedSemaphore

demo = os.getenv("PUBLIC_DEMO") == "1"
video_slot = BoundedSemaphore(1)

key = os.getenv("ACCESS_KEY", "")
origins = os.getenv("ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")


@asynccontextmanager
async def life(app):
    if demo and (key or provider.enabled() or provider.enabled(True)):
        raise RuntimeError("Public demo must not use private credentials")
    if (
        not demo
        and os.getenv("ENV") == "production"
        and (len(key) < 24 or not os.getenv("DATA_DIR") or "*" in origins)
    ):
        raise RuntimeError("Set strong ACCESS_KEY, DATA_DIR and explicit ORIGINS")
    db.init()
    yield


app = FastAPI(title="AEROGUARD", version="1.0", lifespan=life)
api = APIRouter(prefix="/api/v1")
hits = defaultdict(deque)


def error(code, message):
    return JSONResponse({"error": message}, status_code=code)


@app.exception_handler(HTTPError)
async def http_error(request, e):
    return error(e.status_code, e.detail)


@app.exception_handler(RequestValidationError)
async def validation(request, e):
    return error(
        422,
        " / ".join(str(v) for v in e.errors()[0]["loc"]) + " · " + e.errors()[0]["msg"],
    )


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path != "/api/v1/health":
        if key and not secrets.compare_digest(
            request.headers.get("authorization", "").encode(),
            ("Bearer " + key).encode(),
        ):
            return error(401, "Operator key required")
        if demo:
            visitor = request.headers.get("x-demo-session", "")
            if not re.fullmatch("[a-f0-9]{32}", visitor):
                return error(
                    400, "Open the demo in a browser to start a private session"
                )
            if int(request.headers.get("content-length", 0)) > (
                11 * 1024**2 if request.url.path.endswith("/videos") else 32768
            ):
                return error(413, "Public demo accepts clips up to 10 MiB")
            if (
                request.url.path in ("/api/v1/frames", "/api/v1/telemetry")
                and request.method == "POST"
            ):
                return error(403, "Manual ingestion is available in local mode")
        if (
            not demo
            and not key
            and request.client.host
            not in (
                "testclient",
                "127.0.0.1",
                "::1",
                "localhost",
            )
        ):
            return error(403, "Local access only")
        if int(request.headers.get("content-length", 0)) > 52 * 1024**2:
            return error(413, "Upload exceeds 50 MiB")
        if request.method == "POST":
            if (
                request.url.path.endswith("/videos")
                and "content-length" not in request.headers
            ):
                return error(411, "Content length required")
            q = hits[request.client.host]
            now = time.monotonic()
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= 120:
                return error(429, "Retry in one minute")
            q.append(now)
    if demo and request.url.path.endswith("/videos"):
        if not video_slot.acquire(False):
            return error(429, "Another clip is processing. Retry shortly.")
        try:
            return await call_next(request)
        finally:
            video_slot.release()
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "PATCH", "PUT"],
    allow_headers=["Authorization", "Content-Type", "X-Demo-Session"],
)


def connection(request: Request):
    base = (
        visitor_engine(request.headers["x-demo-session"])
        if demo and request.url.path != "/api/v1/health"
        else db.engine
    )
    engine = base.execution_options(reader=True) if request.method == "GET" else base
    with engine.begin() as c:
        yield c


C = Depends(connection, scope="function")
Sid = Annotated[str, Query(min_length=1)]
Limit = Annotated[int, Query(ge=1, le=500)]
Offset = Annotated[int, Query(ge=0)]


@api.get("/health")
def health(c=C):
    return {
        "status": "online",
        "storage": c.exec_driver_sql("SELECT count(*)>=0 FROM records").scalar() == 1,
        "locked": bool(key),
        "demo": demo,
    }


@api.get("/settings")
def settings(c=C):
    return dict(
        rules=ingest.config(c),
        provider=os.getenv("AI_PROVIDER", "Compatible API")
        if provider.enabled()
        else "Local TF-IDF intent classifier",
        vision=provider.enabled(True),
        model=os.getenv("AI_MODEL") if provider.enabled() else None,
        detector=vision.detector() is not None,
        scenarios=list(paths),
    )


@api.put("/settings")
def save(data: Rules, c=C):
    return db.put(c, "settings", data)


@api.get("/zones")
def properties():
    return zones


@api.post("/sessions", status_code=201)
def create(data: Create, c=C):
    return ingest.create(c, data)


@api.get("/sessions")
def sessions(limit: Limit = 100, offset: Offset = 0, c=C):
    return [
        db.get(c, "session", i[0])
        for i in c.exec_driver_sql(
            "SELECT id FROM records WHERE kind='session' ORDER BY rowid DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
    ]


@api.get("/sessions/{sid}")
def session(sid: str, c=C):
    return db.get(c, "session", sid)


@api.post("/sessions/{sid}/start")
def start(sid: str, c=C):
    return ingest.start(c, sid, analyze)


@api.post("/sessions/{sid}/stop")
def stop(sid: str, c=C):
    return ingest.stop(c, sid)


@api.post("/frames")
def frame(data: Frame, c=C):
    return ingest.ingest(c, data, analyze=analyze)


@api.post("/telemetry")
def send(data: DroneTelemetry, c=C):
    return ingest.telemetry(c, data)


@api.get("/telemetry")
def telemetry(session_id: Sid, limit: Limit = 100, offset: Offset = 0, c=C):
    return db.rows(c, "telemetry", session_id, limit=limit, offset=offset)


@api.get("/frames")
@api.get("/events")
def search(
    request: Request,
    session_id: Sid,
    q: Annotated[str, Query(max_length=150)] = "",
    zone: Zone | None = None,
    object_class: Kind | None = None,
    event_type: Event | None = None,
    start: Time | None = None,
    end: Time | None = None,
    timestamp: Time | None = None,
    limit: Limit = 100,
    offset: Offset = 0,
    c=C,
):
    def fmt(t):
        return t.isoformat().replace("+00:00", "Z") if t else None

    return memory.search(
        c,
        session_id,
        "frame" if request.url.path.endswith("/frames") else "event",
        q,
        zone,
        object_class,
        event_type,
        fmt(timestamp or start),
        fmt(timestamp or end),
        limit,
        offset,
    )


@api.get("/frames/{fid}")
def detail(fid: str, radius: Annotated[int, Query(ge=0, le=10)] = 2, c=C):
    f = db.get(c, "frame", fid)
    fs = db.rows(c, "frame", f["session_id"])
    idx = fs.index(f)
    return dict(
        **f,
        surrounding=fs[max(idx - radius, 0) : idx + radius + 1],
        detections=[d for d in db.rows(c, "detection") if d["frame_id"] == fid],
        events=[
            e
            for e in db.rows(c, "event", f["session_id"])
            if fid in e["evidence_frame_ids"]
        ],
    )


@api.get("/objects/{tid}/history")
def history(tid: str, c=C):
    t = db.get(c, "track", tid)
    return dict(
        **t,
        observed_seconds=(
            datetime.fromisoformat(t["last_seen"])
            - datetime.fromisoformat(t["first_seen"])
        ).total_seconds(),
        events=[
            e
            for e in db.rows(c, "event", t["session_id"])
            if e["object_track_id"] == tid
        ],
    )


@api.get("/alerts")
def alerts(
    session_id: Sid,
    status: Status | None = None,
    severity: Severity | None = None,
    limit: Limit = 100,
    offset: Offset = 0,
    c=C,
):
    return [
        a
        for a in db.rows(c, "alert", session_id, reverse=True)
        if (not status or a["status"] == status)
        and (not severity or a["severity"] == severity)
    ][offset : offset + limit]


class Change(Model):
    status: Status


@api.patch("/alerts/{aid}")
def change(aid: str, data: Change, c=C):
    a = SecurityAlert(**db.get(c, "alert", aid))
    e = SecurityEvent(**db.get(c, "event", a.event_id))
    a.status = e.status = data.status
    db.put(c, "event", e)
    return db.put(c, "alert", a)


@api.get("/analytics/summary")
def report(session_id: Sid, c=C):
    return memory.summary(c, session_id)


@api.post("/investigator/query")
def investigate(data: Question, c=C):
    return agent.ask(c, data)


@api.get("/investigator/history")
def queries(session_id: Sid, c=C):
    return db.rows(c, "query", session_id, reverse=True, limit=50)[::-1]


@api.post("/videos", status_code=201)
def upload(file: UploadFile, zone: Zone = "Unknown", start: Time | None = None, c=C):
    if demo and (not file.size or file.size > 10 * 1024**2):
        raise HTTPException(413, "Demo limit is 10 MiB")
    if (
        demo
        and c.exec_driver_sql(
            "SELECT COUNT(*) FROM records WHERE kind='session' AND json_extract(body,'$.processing_mode')='video'"
        ).scalar()
        >= 3
    ):
        raise HTTPException(429, "Demo limit is three clips per tab")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".mp4", ".avi", ".mov", ".webm") or file.content_type not in (
        "video/mp4",
        "video/quicktime",
        "video/webm",
        "video/x-msvideo",
        "video/avi",
    ):
        raise HTTPException(415, "Use MP4, MOV, AVI or WebM")
    if not file.size or file.size > 50 * 1024**2:
        raise HTTPException(413, "Clip must be 1 byte to 50 MiB")
    s = MonitoringSession(
        **ingest.create(c, Create(scenario="manual", start_timestamp=start), Mode.video)
    )
    path = db.root / (s.session_id + ext)
    s.metadata["video"] = path.name
    db.put(c, "session", s)
    ingest.start(c, s.session_id)
    try:
        with path.open("wb") as dest:
            while chunk := file.file.read(1024 * 256):
                dest.write(chunk)
        with path.open("rb") as src:
            header = src.read(12)
        if not (
            header[4:8] == b"ftyp" or header[:4] in (b"RIFF", bytes.fromhex("1a45dfa3"))
        ):
            raise HTTPException(422, "Invalid media signature")
        for f, name in vision.samples(
            path, s.session_id, s.start_timestamp, zone, Rules(**s.metadata["rules"])
        ):
            ingest.ingest(c, f, name, analyze)
        return ingest.stop(c, s.session_id)
    except Exception:
        for p in db.root.glob(s.session_id + "*"):
            p.unlink(missing_ok=True)
        raise


@api.get("/media/{name}")
def media(name: str, c=C):
    if demo:
        db.get(c, "session", name[:16])
    path = db.root / name
    if (
        not re.fullmatch(r"[0-9a-f]{16}(-\d+\.jpg|\.(mp4|avi|mov|webm))", name)
        or not path.is_file()
    ):
        raise HTTPException(404, "Unknown media")
    return FileResponse(path)


@api.post("/frames/{fid}/describe")
def describe(fid: str, c=C):
    f = db.get(c, "frame", fid)
    if not f["media_path"]:
        raise HTTPException(422, "Video frame required")
    result = provider.call(
        provider.Caption, "vision.txt", fid, (db.root / f["media_path"]).read_bytes()
    )
    if not result or result.frame_id != fid:
        raise HTTPException(503, "Vision description unavailable")
    return result


app.include_router(api)
dist = Path(__file__).resolve().parents[1] / "frontend/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="console")
