import hashlib
import os
from pathlib import Path
import subprocess
from uuid import uuid4

import pytest

from backend.app.core.canary import observe_canary, register_canary, verify_registry
from backend.app.core.filesystem import (
    AccessMissing, AccessRejected, MAX_SAMPLE, SampleChanged, SampleUnavailable,
    TrustedFixtureRoot,
)
from backend.app.core.entropy import observe_file
from backend.app.core.magic_bytes import inspect_file
from backend.app.models import CanaryRecord


def test_boundary_rejects_outside_traversal_missing_and_creation(tmp_path):
    root_dir = tmp_path / 'root'
    root_dir.mkdir()
    file = root_dir / 'fixture'
    file.write_bytes(b'fixture')
    unrelated = tmp_path / 'unrelated'
    unrelated.write_bytes(b'untouched')
    root = TrustedFixtureRoot(root_dir)
    assert root.sample(file, 3) == b'fix'
    assert root.metadata(file).size == 7
    with pytest.raises(AccessRejected):
        root.sample(unrelated, 10)
    with pytest.raises(AccessRejected):
        root.sample(Path('../unrelated'), 10)
    with pytest.raises(AccessMissing):
        root.sample(root_dir / 'missing', 10)
    with pytest.raises(AccessRejected):
        root.create(file, b'overwrite')
    with pytest.raises(AccessRejected):
        root.create(root_dir / 'new', b'new')
    assert file.read_bytes() == b'fixture'
    assert unrelated.read_bytes() == b'untouched'
    assert not (root_dir / 'new').exists()


def test_sample_limits_and_complete_read(tmp_path):
    file = tmp_path / 'fixture'
    file.write_bytes(b'12345')
    root = TrustedFixtureRoot(tmp_path)
    assert root.sample(file, 2) == b'12'
    assert root.sample(file, 5, complete=True) == b'12345'
    with pytest.raises(SampleUnavailable):
        root.sample(file, 4, complete=True)
    for limit in (0, -1, MAX_SAMPLE + 1):
        with pytest.raises(ValueError):
            root.sample(file, limit)


def test_simulated_change_between_read_and_recheck(tmp_path, monkeypatch):
    import backend.app.core.filesystem as filesystem
    file = tmp_path / 'fixture'
    file.write_bytes(b'original')
    root = TrustedFixtureRoot(tmp_path)
    original = filesystem.read_sample
    def changing(path, limit):
        result = original(path, limit)
        path.write_bytes(b'changed-size')
        return result
    monkeypatch.setattr(filesystem, 'read_sample', changing)
    with pytest.raises(SampleChanged):
        root.sample(file, 32)


def test_simulated_permission_failure(tmp_path, monkeypatch):
    file = tmp_path / 'fixture'
    file.write_bytes(b'data')
    root = TrustedFixtureRoot(tmp_path)
    original = Path.lstat
    def denied(path, *args, **kwargs):
        if path == file:
            raise PermissionError('simulated')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'lstat', denied)
    with pytest.raises(SampleUnavailable):
        root.sample(file, 8)
    assert observe_file(file, 8, root=root).status == 'unavailable'
    assert inspect_file(file, root=root).status == 'unavailable'


def test_no_implicit_analyzer_access(tmp_path):
    file = tmp_path / 'fixture.pdf'
    file.write_bytes(b'%PDF-1.7')
    assert observe_file(file, 8).status == 'unavailable'
    assert inspect_file(file).status == 'unavailable'


def test_canary_registry_observation_states(db, now, tmp_path, monkeypatch):
    fixture_dir = tmp_path / 'fixtures'
    fixture_dir.mkdir()
    file = fixture_dir / 'canary.txt'
    file.write_bytes(b'baseline')
    record = CanaryRecord(canary_id=uuid4(), root_id=uuid4(), relative_path='canary.txt',
                          baseline_sha256=hashlib.sha256(b'baseline').hexdigest(), created_at=now)
    register_canary(db, record)
    assert file.read_bytes() == b'baseline'
    assert verify_registry(db, record)
    root = TrustedFixtureRoot(fixture_dir, root_id=record.root_id)
    assert observe_canary(db, record, root).status == 'available'
    file.write_bytes(b'altered')
    assert observe_canary(db, record, root).status == 'changed'
    file.unlink()
    assert observe_canary(db, record, root).status == 'missing'
    assert observe_canary(db, record, None).status == 'unavailable'
    assert observe_canary(db, record.model_copy(update={'baseline_sha256': '0' * 64}), None).status == 'rejected'
    assert observe_canary(db, record.model_copy(update={'baseline_sha256': '0' * 64}), root).status == 'rejected'
    def unavailable(*args, **kwargs):
        raise SampleUnavailable('simulated')
    monkeypatch.setattr(root, 'sample', unavailable)
    assert observe_canary(db, record, root).status == 'unavailable'
    assert verify_registry(db, record)


def test_real_symlink_rejected(tmp_path):
    root_dir = tmp_path / 'root'
    root_dir.mkdir()
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / 'fixture').write_bytes(b'outside')
    link = root_dir / 'link'
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f'Windows symlink creation unavailable: {exc.winerror if hasattr(exc, "winerror") else exc}')
    with pytest.raises(AccessRejected):
        TrustedFixtureRoot(root_dir).sample(link / 'fixture', 8)
    assert (outside / 'fixture').read_bytes() == b'outside'


@pytest.mark.skipif(os.name != 'nt', reason='Windows junction test')
def test_real_windows_junction_rejected(tmp_path):
    root_dir = tmp_path / 'root'
    root_dir.mkdir()
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / 'fixture').write_bytes(b'outside')
    junction = root_dir / 'junction'
    result = subprocess.run(['cmd', '/d', '/c', 'mklink', '/J', str(junction), str(outside)],
                            capture_output=True, text=True, check=False)
    if result.returncode:
        pytest.skip(f'Windows junction creation unavailable (exit {result.returncode})')
    try:
        with pytest.raises(AccessRejected):
            TrustedFixtureRoot(root_dir).sample(junction / 'fixture', 8)
        assert (outside / 'fixture').read_bytes() == b'outside'
    finally:
        junction.rmdir()


def test_simulated_path_replacement_reports_unstable_identity(tmp_path, monkeypatch):
    import backend.app.core.filesystem as filesystem
    file = tmp_path / 'fixture'
    replacement = tmp_path / 'replacement'
    file.write_bytes(b'original')
    replacement.write_bytes(b'replaced')
    root = TrustedFixtureRoot(tmp_path)
    original = filesystem.read_sample
    def replace_after_read(path, limit):
        result = original(path, limit)
        replacement.replace(path)
        return result
    monkeypatch.setattr(filesystem, 'read_sample', replace_after_read)
    with pytest.raises(SampleChanged):
        root.sample(file, 8)


def test_canary_root_identity_must_match(db, now, tmp_path):
    record = CanaryRecord(canary_id=uuid4(), root_id=uuid4(), relative_path='canary',
                          baseline_sha256=hashlib.sha256(b'data').hexdigest(), created_at=now)
    (tmp_path / 'canary').write_bytes(b'data')
    register_canary(db, record)
    assert observe_canary(db, record, TrustedFixtureRoot(tmp_path, root_id=uuid4())).status == 'rejected'


def test_root_and_windows_stream_restrictions(tmp_path):
    import tempfile
    with pytest.raises(AccessRejected):
        TrustedFixtureRoot(Path(tempfile.gettempdir()))
    with pytest.raises(AccessRejected):
        TrustedFixtureRoot(Path('relative-root'))
    root = TrustedFixtureRoot(tmp_path)
    with pytest.raises(AccessRejected):
        root.sample(Path('file:stream'), 8)
    absent_root = TrustedFixtureRoot(tmp_path / 'absent-root')
    with pytest.raises(SampleUnavailable):
        absent_root.sample('file', 8)


def test_unavailable_file_identity_is_not_accepted():
    from types import SimpleNamespace
    from backend.app.core.filesystem import _identity
    with pytest.raises(SampleUnavailable):
        _identity(SimpleNamespace(st_ino=0))
