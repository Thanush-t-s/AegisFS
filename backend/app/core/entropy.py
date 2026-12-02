"""Bounded Shannon entropy observations, never a malware classifier."""
from collections import Counter
from math import log2
from pathlib import Path
from backend.app.models import EntropyObservation, ObservationStatus
from backend.app.core.sampling import SampleUnavailable, SampleChanged
from backend.app.core.filesystem import TrustedFixtureRoot, AccessMissing, AccessRejected

def shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    n = len(data)
    return -sum((count / n) * log2(count / n) for count in Counter(data).values())

def observe_file(path: Path, max_bytes: int, *, root: TrustedFixtureRoot | None = None) -> EntropyObservation:
    if not 1 <= max_bytes <= 16 * 1024 * 1024:
        raise ValueError("invalid sample size")
    if root is None:
        return EntropyObservation(status=ObservationStatus.UNAVAILABLE, reason="fixture root required")
    try:
        data = root.sample(path, max_bytes)
        return EntropyObservation(status=ObservationStatus.AVAILABLE, bits_per_byte=shannon_entropy(data), sample_size=len(data))
    except SampleChanged:
        return EntropyObservation(status=ObservationStatus.CHANGED, reason="file changed during read")
    except (SampleUnavailable, AccessMissing, AccessRejected):
        return EntropyObservation(status=ObservationStatus.UNAVAILABLE, reason="file unavailable")

def entropy_delta(baseline: EntropyObservation | None, current: EntropyObservation) -> float | None:
    if baseline is None or baseline.bits_per_byte is None or current.bits_per_byte is None:
        return None
    return current.bits_per_byte - baseline.bits_per_byte
