"""Single-worker public demo, with a separate SQLite file for each browser capability."""

from functools import lru_cache
from threading import Lock
from sqlalchemy import create_engine, event
from sqlalchemy.pool import NullPool
from fastapi import HTTPException
from . import db

lock = Lock()


@lru_cache(maxsize=32)
def _engine(capability):
    path = db.root / (capability + ".db")
    if not path.exists() and len(list(db.root.glob("*.db"))) > 1000:
        raise HTTPException(503, "Demo capacity reached")
    engine = create_engine(
        "sqlite:///" + str(path),
        poolclass=NullPool,
        connect_args={"timeout": 20, "check_same_thread": False},
    )
    event.listen(engine, "connect", db.setup)
    event.listen(engine, "begin", db.begin)
    db.init(engine)
    return engine


def visitor_engine(capability):
    with lock:
        return _engine(capability)
