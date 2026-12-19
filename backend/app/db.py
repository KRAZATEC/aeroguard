import os, json, re
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from fastapi import HTTPException

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
root = Path(
    os.getenv("DATA_DIR", Path(__file__).resolve().parents[2] / "data/runtime")
).resolve()
root.mkdir(parents=True, exist_ok=True)
engine = create_engine(
    "sqlite:///" + str(root / "estate.db"),
    connect_args={"timeout": 20, "check_same_thread": False},
)


@event.listens_for(engine, "connect")
def setup(c, _):
    c.execute("pragma journal_mode=WAL")
    c.isolation_level = None


@event.listens_for(engine, "begin")
def begin(c):
    c.exec_driver_sql(
        "BEGIN" if c.get_execution_options().get("reader") else "BEGIN IMMEDIATE"
    )


def init(target=engine):
    with target.begin() as c:
        c.exec_driver_sql("""CREATE TABLE IF NOT EXISTS records (
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, sid TEXT, stamp TEXT, body TEXT CHECK(json_valid(body)),
        zone TEXT AS (json_extract(body,'$.zone_id')),
        category TEXT AS (coalesce(json_extract(body,'$.event_type'),json_extract(body,'$.object_class'))))""")
        for i, key in enumerate(
            ["sid,kind,stamp", "kind,zone", "kind,category", "kind,stamp"]
        ):
            c.exec_driver_sql(f"CREATE INDEX IF NOT EXISTS ix{i} ON records({key})")
        c.exec_driver_sql(
            """CREATE UNIQUE INDEX IF NOT EXISTS ordinal ON records(sid,json_extract(body,'$.frame_number')) WHERE kind='frame'"""
        )
        c.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS sample ON records(sid,stamp) WHERE kind='telemetry'"
        )
        c.exec_driver_sql(
            "CREATE VIRTUAL TABLE IF NOT EXISTS memory USING fts5(id UNINDEXED,content)"
        )
        c.exec_driver_sql(
            "UPDATE records SET stamp=substr(stamp,1,19)||'.000000Z' WHERE length(stamp)=20 AND stamp LIKE '%Z'"
        )


def sortable(stamp):
    # Keep whole seconds ordered before fractional samples from that second.
    if stamp and len(stamp) == 20 and stamp.endswith("Z"):
        return stamp[:-1] + ".000000Z"
    return stamp


def put(c, k, m):
    d = m.model_dump(mode="json")
    key = d[k + "_id"] if k != "settings" else "config"
    stamp = next(
        (
            d[f]
            for f in ("timestamp", "start_timestamp", "first_seen", "created_at")
            if f in d
        ),
        None,
    )
    c.exec_driver_sql(
        """INSERT INTO records VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body, stamp=excluded.stamp""",
        (key, k, d.get("session_id"), sortable(stamp), json.dumps(d)),
    )
    if k in ("frame", "event"):
        c.exec_driver_sql(
            "DELETE FROM memory WHERE rowid=(SELECT rowid FROM records WHERE id=?)",
            (key,),
        )
        c.exec_driver_sql(
            "INSERT INTO memory(rowid,id,content) SELECT rowid,id,? FROM records WHERE id=?",
            (
                " ".join(
                    [
                        d["description"],
                        d["zone_id"],
                        str(d.get("objects", "")),
                        d.get("event_type", ""),
                    ]
                ),
                key,
            ),
        )
    return d


def rows(
    c,
    k,
    sid=None,
    *,
    q="",
    zone=None,
    category=None,
    lo=None,
    hi=None,
    limit=-1,
    offset=0,
    reverse=False,
):
    sql = "SELECT body FROM records WHERE kind=?"
    args = [k]
    for field, value in [
        ("sid=", sid),
        ("zone=", zone),
        ("category=", category),
        ("stamp>=", sortable(lo)),
        ("stamp<=", sortable(hi)),
    ]:
        if value is not None:
            sql += " AND " + field + "?"
            args.append(value)
    if q:
        terms = re.findall(r"\w+", q)
        if not terms:
            return []
        sql += " AND rowid IN (SELECT rowid FROM memory WHERE memory MATCH ?)"
        args.append(" AND ".join('"' + w + '"*' for w in terms))
    order = " DESC" if reverse else " ASC"
    return [
        json.loads(r[0])
        for r in c.exec_driver_sql(
            sql + " ORDER BY stamp" + order + ",rowid" + order + " LIMIT ? OFFSET ?",
            tuple(args + [limit, offset]),
        )
    ]


def get(c, k, key):
    raw = c.exec_driver_sql(
        "SELECT body FROM records WHERE kind=? AND id=?", (k, key)
    ).scalar()
    if raw is None:
        raise HTTPException(404, k + " not found")
    return json.loads(raw)
