"""Frozen model identity and failure fallback for the supervised launcher."""
import json
import os
from pathlib import Path

import pytest

from backend.app.server import MODEL_ID, load_original_model


@pytest.mark.skipif(os.name != 'nt', reason='Windows DACL verification')
def test_identity_key_inherits_private_acl_and_acl_failure_prevents_key(monkeypatch):
    import win32security
    from backend.app.server import secure_identity_directory, create_ephemeral_certificate
    with secure_identity_directory() as directory:
        _, _, key = create_ephemeral_certificate(directory)
        descriptor = win32security.GetNamedSecurityInfo(str(key), win32security.SE_FILE_OBJECT,
                                                        win32security.DACL_SECURITY_INFORMATION)
        assert descriptor.GetSecurityDescriptorDacl().GetAceCount() == 1
    with secure_identity_directory() as directory:
        def fail(*args):
            raise OSError('controlled ACL failure')
        monkeypatch.setattr(win32security, 'SetNamedSecurityInfo', fail)
        with pytest.raises(OSError):
            create_ephemeral_certificate(directory)
        assert not (Path(directory) / 'key.pem').exists()


@pytest.mark.skipif(os.name != 'nt', reason='Windows parent verification')
def test_identity_parent_rejection_prevents_directory_creation(monkeypatch):
    import backend.app.server as server
    def reject(_parent):
        raise RuntimeError('controlled unsafe parent')
    monkeypatch.setattr(server, 'verify_identity_parent', reject)
    with pytest.raises(RuntimeError, match='unsafe parent'):
        with server.secure_identity_directory():
            pytest.fail('Unsafe parent accepted')


@pytest.mark.skipif(os.name != 'nt', reason='Windows DACL verification')
@pytest.mark.parametrize('unsafe_right', [0x2, 0x40])
def test_identity_parent_rejects_real_everyone_write_access(tmp_path, unsafe_right):
    import win32security
    from backend.app.server import verify_identity_parent
    directory = tmp_path / 'owned-parent'
    directory.mkdir()
    descriptor = win32security.GetNamedSecurityInfo(str(directory), win32security.SE_FILE_OBJECT,
                                                    win32security.DACL_SECURITY_INFORMATION)
    acl = descriptor.GetSecurityDescriptorDacl()
    everyone = win32security.CreateWellKnownSid(win32security.WinWorldSid, None)
    acl.AddAccessAllowedAce(win32security.ACL_REVISION, unsafe_right, everyone)
    win32security.SetNamedSecurityInfo(str(directory), win32security.SE_FILE_OBJECT,
                                       win32security.DACL_SECURITY_INFORMATION, None, None, acl, None)
    with pytest.raises(RuntimeError, match='Writable identity ancestry'):
        verify_identity_parent(directory)


@pytest.mark.skipif(os.name != 'nt', reason='Windows reparse verification')
def test_identity_parent_rejects_real_reparse_point(tmp_path):
    from backend.app.server import verify_identity_parent
    target = tmp_path / 'owned-target'
    target.mkdir()
    link = tmp_path / 'owned-link'
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f'Directory symlink unavailable: {exc.winerror}')
    with pytest.raises(RuntimeError, match='Unsafe identity ancestry'):
        verify_identity_parent(link)


def test_missing_and_corrupt_models_are_unavailable(tmp_path):
    assert load_original_model(None).model_state == 'model_unavailable'
    assert load_original_model(tmp_path).model_state == 'model_unavailable'
    (tmp_path / (MODEL_ID + '.json')).write_text('{bad json', encoding='utf-8')
    assert load_original_model(tmp_path).model_state == 'model_unavailable'


def test_original_freeze_and_tampered_copy(tmp_path):
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        pytest.skip('original Windows local artifact not available')
    directory = Path(base) / 'AegisFS' / 'phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77'
    artifact = directory / (MODEL_ID + '.json')
    if not artifact.is_file():
        pytest.skip('original local artifact not available')
    runtime = load_original_model(directory)
    assert runtime.model_state == 'model_ready'
    data = runtime.model.data
    assert data['model_id'] == MODEL_ID
    assert data['model_version'] == 'iforest-json-1'
    assert data['threshold'] == -0.6546193187585628
    assert len(data['feature_names']) == 15
    assert len(data['trees']) == 32
    # A self-consistent envelope for a modified model still fails the freeze pin.
    import hashlib
    envelope = json.loads(artifact.read_bytes())
    envelope['model']['threshold'] = -0.6
    payload = json.dumps(envelope['model'], sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    envelope['sha256'] = hashlib.sha256(payload).hexdigest()
    (tmp_path / artifact.name).write_text(json.dumps(envelope), encoding='utf-8')
    assert load_original_model(tmp_path).model_state == 'model_unavailable'
