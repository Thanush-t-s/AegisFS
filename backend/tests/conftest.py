from datetime import datetime, timezone
from uuid import uuid4
import pytest
from backend.app.database import Database
from backend.app.models import FileEvent

@pytest.fixture
def now():
    return datetime(2025, 1, 1, tzinfo=timezone.utc)

@pytest.fixture
def event(now):
    return FileEvent(event_id=uuid4(), session_id=uuid4(), root_id=uuid4(), source="test", observed_at=now, elapsed_ns=1, operation="modify", relative_path="file.txt")

@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "test.sqlite")
    database.initialize()
    return database
