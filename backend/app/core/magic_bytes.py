"""Small fixed-prefix checks; container signatures do not validate documents."""
from pathlib import Path
from backend.app.models import SignatureObservation, SignatureStatus
from backend.app.core.sampling import SampleUnavailable, SampleChanged
from backend.app.core.filesystem import TrustedFixtureRoot, AccessMissing, AccessRejected

SIGNATURES = {"pdf": b"%PDF-", "png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8\xff", "zip": b"PK\x03\x04", "gzip": b"\x1f\x8b"}
EXTENSIONS = {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".zip": "zip", ".docx": "zip", ".xlsx": "zip", ".pptx": "zip", ".gz": "gzip"}
# Empty and spanned ZIP archives use alternate standard prefixes.
ZIP_PREFIXES = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")

def inspect_bytes(data: bytes, suffix: str) -> SignatureObservation:
    expected = EXTENSIONS.get(suffix.lower())
    if expected is None:
        return SignatureObservation(status=SignatureStatus.UNSUPPORTED)
    prefixes = ZIP_PREFIXES if expected == "zip" else (SIGNATURES[expected],)
    detected = next((name for name, sig in SIGNATURES.items() if data.startswith(sig)), None)
    if any(data.startswith(p) for p in ZIP_PREFIXES):
        detected = "zip"
    if any(data.startswith(p) for p in prefixes):
        return SignatureObservation(status=SignatureStatus.MATCH, expected_format=expected, detected_format=detected, reason="container prefix only" if expected == "zip" else None)
    if any(p.startswith(data) for p in prefixes):
        return SignatureObservation(status=SignatureStatus.INSUFFICIENT, expected_format=expected)
    return SignatureObservation(status=SignatureStatus.MISMATCH, expected_format=expected, detected_format=detected)

def inspect_file(path: Path, max_bytes: int = 32, *, root: TrustedFixtureRoot | None = None) -> SignatureObservation:
    if not 8 <= max_bytes <= 4096:
        raise ValueError("invalid signature sample size")
    if root is None:
        return SignatureObservation(status=SignatureStatus.UNAVAILABLE, reason="fixture root required")
    try:
        return inspect_bytes(root.sample(path, max_bytes), Path(path).suffix)
    except SampleChanged:
        return SignatureObservation(status=SignatureStatus.CHANGED, reason="file changed during read")
    except (SampleUnavailable, AccessMissing, AccessRejected):
        return SignatureObservation(status=SignatureStatus.UNAVAILABLE, reason="file unavailable")
