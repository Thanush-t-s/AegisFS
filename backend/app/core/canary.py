"""Canary metadata registry and restricted disposable-fixture observation."""
from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
from pathlib import Path

from backend.app.database import Database
from backend.app.models import CanaryRecord
from backend.app.core.filesystem import TrustedFixtureRoot, AccessMissing, AccessRejected, MAX_SAMPLE
from backend.app.core.sampling import SampleChanged, SampleUnavailable


def register_canary(db: Database, record: CanaryRecord) -> None:
    """Register supplied metadata only; does not create or access a file."""
    db.insert_canary(record)


def verify_registry(db: Database, record: CanaryRecord) -> bool:
    """Compare registry metadata, not file content or authenticity."""
    return db.get(CanaryRecord, record.canary_id) == record


class CanaryStatus(str, Enum):
    AVAILABLE = 'available'
    CHANGED = 'changed'
    MISSING = 'missing'
    UNAVAILABLE = 'unavailable'
    REJECTED = 'rejected'


@dataclass(frozen=True)
class CanaryObservation:
    status: CanaryStatus
    reason: str | None = None


def observe_canary(db: Database, record: CanaryRecord, root: TrustedFixtureRoot | None) -> CanaryObservation:
    """Compare a registered fixture with its baseline; evidence, not a verdict.

    The caller binds the authorized root ID when constructing the boundary.
    No arbitrary root is inferred.
    """
    if not verify_registry(db, record):
        return CanaryObservation(CanaryStatus.REJECTED, 'registry metadata does not match')
    if root is None:
        return CanaryObservation(CanaryStatus.UNAVAILABLE, 'fixture root unavailable')
    if root.root_id != record.root_id:
        return CanaryObservation(CanaryStatus.REJECTED, 'fixture root identity does not match')
    try:
        data = root.sample(Path(record.relative_path), MAX_SAMPLE, complete=True)
    except AccessRejected:
        return CanaryObservation(CanaryStatus.REJECTED, 'fixture path rejected')
    except AccessMissing:
        return CanaryObservation(CanaryStatus.MISSING, 'fixture missing')
    except SampleChanged:
        return CanaryObservation(CanaryStatus.UNAVAILABLE, 'fixture changed during observation')
    except SampleUnavailable:
        return CanaryObservation(CanaryStatus.UNAVAILABLE, 'fixture observation unavailable')
    if sha256(data).hexdigest() != record.baseline_sha256:
        return CanaryObservation(CanaryStatus.CHANGED, 'baseline differs')
    return CanaryObservation(CanaryStatus.AVAILABLE)
