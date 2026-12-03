"""Test-only substitution for the launcher's otherwise private temporary root."""
import os
from pathlib import Path
import tempfile

_original = tempfile.TemporaryDirectory


def _directory(*args, **kwargs):
    if not args and kwargs == {'prefix': 'aegisfs-monitored-'}:
        root = Path(os.environ['AEGISFS_TEST_WATCH_ROOT'])
        parent = root.parent
        if (root.name != 'watch' or not parent.name.startswith('aegisfs-e2e-')
                or parent.parent.resolve() != Path(tempfile.gettempdir()).resolve()
                or root.is_symlink() or parent.is_symlink() or not root.is_dir()
                or root.resolve() != root.absolute()):
            raise RuntimeError('Invalid test fixture root')

        class OwnedFixture:
            def __enter__(self):
                return str(root)

            def __exit__(self, *_):
                pass  # The owning test process performs cleanup after shutdown.

        return OwnedFixture()
    return _original(*args, **kwargs)


tempfile.TemporaryDirectory = _directory
