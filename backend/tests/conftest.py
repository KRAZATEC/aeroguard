import os, tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp()
import pytest
from app.db import init, engine

init()


@pytest.fixture
def db():
    with engine.connect() as c:
        with c.begin() as tx:
            yield c
            tx.rollback()
