"""Bounded regular-file sampling for trusted, caller-selected paths.

This is not a handle-relative root sandbox and must not be used with an
adversary able to replace any path component or leaf. Opens may block;
no root containment or timing guarantee is provided.
"""
import os
import stat
from pathlib import Path

class SampleUnavailable(Exception):
    pass

class SampleChanged(Exception):
    pass

def read_sample(path: Path, limit: int) -> bytes:
    if not 1 <= limit <= 16 * 1024 * 1024:
        raise ValueError("invalid sample limit")
    try:
        before_path = path.lstat()
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        if not stat.S_ISREG(before_path.st_mode) or getattr(before_path, "st_file_attributes", 0) & reparse:
            raise SampleUnavailable("not a regular non-reparse file")
        with path.open("rb", buffering=0) as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or (before.st_dev, before.st_ino) != (before_path.st_dev, before_path.st_ino):
                raise SampleChanged("file replaced before read")
            data = stream.read(limit)
            after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise SampleChanged("file changed during read")
        return data
    except OSError as exc:
        raise SampleUnavailable("file unavailable") from exc
