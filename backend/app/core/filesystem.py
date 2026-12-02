"""Restricted, read-only access to explicitly trusted disposable fixtures.

The caller must control the root and every path component for the duration of
an operation. Path checks and identity rechecks detect some mistakes and
changes; they do not provide a handle-relative sandbox or prevent races.
Never use this boundary for adversarial or uncontrolled event paths.
"""
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID
import stat
import tempfile

from backend.app.core.sampling import read_sample, SampleChanged, SampleUnavailable

MAX_SAMPLE = 16 * 1024 * 1024


class AccessRejected(Exception):
    """The supplied path or operation is outside this restricted contract."""


class AccessMissing(Exception):
    """The requested fixture does not exist."""


@dataclass(frozen=True)
class FileMetadata:
    device: int
    inode: int
    size: int
    mtime_ns: int


def _identity(st):
    if not st.st_ino:
        raise SampleUnavailable('file identity unavailable')
    return FileMetadata(st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def _reparse(st):
    return bool(getattr(st, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)) or stat.S_ISLNK(st.st_mode)


class TrustedFixtureRoot:
    """An explicit caller assertion, not proof, of a controlled stable root.

    Only pre-existing regular files under this root may be observed. The
    constructor performs no file creation and must not be given personal or
    uncontrolled directories. No active operation is supported.
    """
    def __init__(self, root: Path, *, root_id: UUID | None = None):
        root = Path(root)
        if not root.is_absolute() or '..' in root.parts:
            raise AccessRejected('root must be an absolute normalized path')
        temp_root = Path(tempfile.gettempdir()).absolute()
        try:
            lexical = root.relative_to(temp_root)
            resolved = root.resolve().relative_to(temp_root.resolve())
        except ValueError as exc:
            raise AccessRejected('fixture root must be below system temporary directory') from exc
        except (OSError, RuntimeError) as exc:
            raise SampleUnavailable('fixture root unavailable') from exc
        if not lexical.parts or not resolved.parts:
            raise AccessRejected('system temporary directory itself is not a fixture root')
        self.root = root
        self.root_id = root_id

    def validate(self, path: Path) -> Path:
        path = Path(path)
        if '..' in path.parts:
            raise AccessRejected('parent traversal rejected')
        if path.is_absolute():
            try:
                relative = path.relative_to(self.root)
            except ValueError as exc:
                raise AccessRejected('outside authorized root') from exc
        else:
            if path.anchor:
                raise AccessRejected('anchored path rejected')
            relative = path
        if not relative.parts:
            raise AccessRejected('file path required')
        if any(':' in part for part in relative.parts):
            raise AccessRejected('alternate stream or invalid component rejected')
        candidate = self.root / relative
        # Check the root separately: an absent root is unavailable, not a
        # missing fixture. Ancestors remain part of the caller's assertion.
        try:
            root_st = self.root.lstat()
        except OSError as exc:
            raise SampleUnavailable('fixture root unavailable') from exc
        if _reparse(root_st) or not stat.S_ISDIR(root_st.st_mode):
            raise AccessRejected('invalid fixture root')
        try:
            current = self.root
            for index, part in enumerate(relative.parts):
                current = current / part
                st = current.lstat()
                if _reparse(st):
                    raise AccessRejected('link or reparse point rejected')
                if index < len(relative.parts) - 1 and not stat.S_ISDIR(st.st_mode):
                    raise AccessRejected('non-directory path component')
                if index == len(relative.parts) - 1 and not stat.S_ISREG(st.st_mode):
                    raise AccessRejected('not a regular file')
        except FileNotFoundError as exc:
            raise AccessMissing('fixture missing') from exc
        except OSError as exc:
            raise SampleUnavailable('fixture unavailable') from exc
        return candidate

    def metadata(self, path: Path) -> FileMetadata:
        candidate = self.validate(path)
        try:
            st = candidate.lstat()
            if _reparse(st) or not stat.S_ISREG(st.st_mode):
                raise SampleChanged('fixture changed')
            return _identity(st)
        except OSError as exc:
            raise SampleUnavailable('fixture unavailable') from exc

    def sample(self, path: Path, limit: int, *, complete: bool = False) -> bytes:
        if not 1 <= limit <= MAX_SAMPLE:
            raise ValueError('invalid sample limit')
        candidate = self.validate(path)
        before = self.metadata(candidate)
        if complete and before.size > limit:
            raise SampleUnavailable('fixture exceeds complete-read limit')
        data = read_sample(candidate, limit)
        try:
            after = self.metadata(candidate)
        except (AccessMissing, AccessRejected) as exc:
            raise SampleChanged('fixture changed') from exc
        if before != after or (complete and len(data) != before.size):
            raise SampleChanged('fixture changed during read')
        return data

    def create(self, path: Path, data: bytes) -> None:
        raise AccessRejected('file creation is unsupported')
