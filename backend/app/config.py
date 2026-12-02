"""Explicit configuration: constructing settings has no filesystem side effects."""
from pathlib import Path
import tempfile
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    app_data_dir: Path
    monitored_test_dir: Path
    database_path: Path
    max_sample_bytes: int = Field(default=65536, ge=1, le=16 * 1024 * 1024)
    window_seconds: int = Field(default=60, ge=1, le=86400)
    window_event_limit: int = Field(default=10000, ge=1, le=1000000)
    signature_sample_bytes: int = Field(default=32, ge=8, le=4096)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @model_validator(mode="after")
    def boundaries(self):
        paths = (self.app_data_dir, self.monitored_test_dir, self.database_path)
        if any(not p.is_absolute() or ".." in p.parts for p in paths):
            raise ValueError("paths must be absolute and contain no traversal")
        app, test, db = (p.resolve(strict=False) for p in paths)
        temp_root = Path(tempfile.gettempdir()).resolve()
        if temp_root not in test.parents:
            raise ValueError("test directory must be below the system temporary directory")
        if app == Path(app.anchor) or test == Path(test.anchor) or app == test:
            raise ValueError("roots must be distinct non-root directories")
        if test in app.parents or app in test.parents:
            raise ValueError("test and application data directories must not overlap")
        if db == app or app not in db.parents:
            raise ValueError("database must be inside application data directory")
        return self
