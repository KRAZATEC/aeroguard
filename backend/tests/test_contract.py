import pytest
from app.schemas import *


def test_timezone_required():
    with pytest.raises(ValueError):
        Create(start_timestamp="2026-01-01T10:00:00")


def test_invalid_frame():
    with pytest.raises(ValueError):
        Frame(
            session_id="s",
            timestamp=datetime.now(UTC),
            zone_id="Z01",
            frame_number=0,
            description=" ",
        )
