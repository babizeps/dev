from datetime import datetime, timezone
from pathlib import Path

import pytest

from lage import db

FIXTURES = Path(__file__).parent / "fixtures"
SINCE = datetime(2025, 12, 1, tzinfo=timezone.utc)


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("lage.http.time.sleep", lambda _: None)


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()
