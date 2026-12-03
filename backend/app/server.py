"""Local-only launcher. Capability is read from inherited stdin, never arguments."""
import argparse
import base64
import datetime
import hashlib
import hmac
import json
import ipaddress
import os
import socket
import secrets
import shutil
import sys
import tempfile
from contextlib import contextmanager
from threading import Thread
from pathlib import Path
from uuid import uuid4

import uvicorn

from backend.app.api import create_app
from backend.app.core.filesystem import TrustedFixtureRoot
from backend.app.core.ml import ModelRuntime, load_model


def verify_identity_parent(parent):
    """Reject a Windows ancestry writable or replaceable by other principals."""
    import win32api
    import win32security
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32security.TOKEN_QUERY)
    user = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    trusted = {win32security.ConvertSidToStringSid(user), 'S-1-5-18', 'S-1-5-32-544'}
    installer, _, _ = win32security.LookupAccountName(None, r'NT SERVICE\TrustedInstaller')
    trusted.add(win32security.ConvertSidToStringSid(installer))
    current = Path(parent).absolute()
    immediate = True
    while True:
        stat = os.stat(current, follow_symlinks=False)
        if stat.st_file_attributes & 0x400 or not current.is_dir():
            raise RuntimeError('Unsafe identity ancestry')
        descriptor = win32security.GetNamedSecurityInfo(str(current), win32security.SE_FILE_OBJECT,
            win32security.DACL_SECURITY_INFORMATION | win32security.OWNER_SECURITY_INFORMATION)
        if win32security.ConvertSidToStringSid(descriptor.GetSecurityDescriptorOwner()) not in trusted:
            raise RuntimeError('Untrusted identity ancestry owner')
        acl = descriptor.GetSecurityDescriptorDacl()
        if acl is None:
            raise RuntimeError('Unrestricted identity ancestry')
        for index in range(acl.GetAceCount()):
            ace = acl.GetAce(index)
            kind, flags = ace[0]
            if kind not in (win32security.ACCESS_ALLOWED_ACE_TYPE, win32security.ACCESS_DENIED_ACE_TYPE):
                raise RuntimeError('Unsupported identity ancestry ACL')
            if kind != win32security.ACCESS_ALLOWED_ACE_TYPE or flags & win32security.INHERIT_ONLY_ACE:
                continue
            if win32security.ConvertSidToStringSid(ace[2]) in trusted:
                continue
            # DELETE, DELETE_CHILD, WRITE_DAC, WRITE_OWNER and generic write/all
            # permit replacement or ACL changes. The direct parent also must not
            # permit creation of entries by unrelated principals.
            forbidden = 0x10000 | 0x40 | 0x10 | 0x100 | 0x40000 | 0x80000 | 0x10000000 | 0x40000000
            if immediate:
                forbidden |= 0x2 | 0x4
            if ace[1] & forbidden:
                raise RuntimeError('Writable identity ancestry')
        if current.parent == current:
            break
        current = current.parent
        immediate = False


@contextmanager
def secure_identity_directory():
    """Create the Windows identity directory with its private ACL atomically."""
    if os.name != 'nt':
        with tempfile.TemporaryDirectory(prefix='aegisfs-identity-') as directory:
            yield directory
        return
    import ntsecuritycon
    import pywintypes
    import win32api
    import win32file
    import win32security
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32security.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    acl = win32security.ACL()
    acl.AddAccessAllowedAceEx(win32security.ACL_REVISION,
                              win32security.OBJECT_INHERIT_ACE | win32security.CONTAINER_INHERIT_ACE,
                              ntsecuritycon.FILE_ALL_ACCESS, sid)
    descriptor = win32security.SECURITY_DESCRIPTOR()
    descriptor.SetSecurityDescriptorDacl(1, acl, 0)
    descriptor.SetSecurityDescriptorControl(win32security.SE_DACL_PROTECTED, win32security.SE_DACL_PROTECTED)
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = descriptor
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        raise RuntimeError('Identity parent unavailable')
    parent = Path(base) / 'AegisFS'
    if not parent.exists():
        verify_identity_parent(Path(base))
        parent.mkdir(exist_ok=True)
    verify_identity_parent(parent)
    directory = parent / ('aegisfs-identity-' + secrets.token_hex(16))
    win32file.CreateDirectory(str(directory), attributes)
    try:
        verify_identity_parent(parent)
        yield str(directory)
    finally:
        shutil.rmtree(directory)


def create_ephemeral_certificate(directory):
    """Create a per-launch loopback server identity in a private temporary directory."""
    protect_identity_directory(directory)
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'AegisFS loopback')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), True)
            .sign(key, hashes.SHA256()))
    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    cert_path, key_path = Path(directory) / 'cert.pem', Path(directory) / 'key.pem'
    cert_path.write_bytes(cert_pem)
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return cert_pem, cert_path, key_path


def protect_identity_directory(directory):
    """Fail closed unless the identity directory is private to this Windows user."""
    if os.name != 'nt':
        os.chmod(directory, 0o700)
        if os.stat(directory).st_mode & 0o077:
            raise RuntimeError('Identity directory permissions are not private')
        return
    import ntsecuritycon
    import win32api
    import win32security
    if os.stat(directory, follow_symlinks=False).st_file_attributes & 0x400:
        raise RuntimeError('Identity directory is a reparse point')
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32security.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    acl = win32security.ACL()
    acl.AddAccessAllowedAceEx(win32security.ACL_REVISION,
                              win32security.OBJECT_INHERIT_ACE | win32security.CONTAINER_INHERIT_ACE,
                              ntsecuritycon.FILE_ALL_ACCESS, sid)
    info = win32security.DACL_SECURITY_INFORMATION | win32security.PROTECTED_DACL_SECURITY_INFORMATION
    win32security.SetNamedSecurityInfo(str(directory), win32security.SE_FILE_OBJECT, info, None, None, acl, None)
    descriptor = win32security.GetNamedSecurityInfo(str(directory), win32security.SE_FILE_OBJECT,
                                                     win32security.DACL_SECURITY_INFORMATION)
    actual = descriptor.GetSecurityDescriptorDacl()
    control, _ = descriptor.GetSecurityDescriptorControl()
    if (not control & win32security.SE_DACL_PROTECTED or actual is None or actual.GetAceCount() != 1):
        raise RuntimeError('Identity directory ACL is not private')
    ace = actual.GetAce(0)
    if (ace[0][0] != win32security.ACCESS_ALLOWED_ACE_TYPE or ace[2] != sid or
            ace[1] != ntsecuritycon.FILE_ALL_ACCESS or
            ace[0][1] != win32security.OBJECT_INHERIT_ACE | win32security.CONTAINER_INHERIT_ACE):
        raise RuntimeError('Identity directory ACL is not private')

# Frozen Phase 2B payload identity, recorded independently in docs/PROGRESS.md.
MODEL_ID = 'e73bccd3-cee0-4de9-adf1-c9330eaa2a52'
MODEL_SHA256 = 'a15dd5cdefcd9692b28b75273bfce011c1a67ccb53553239ef46a241db60f072'


def load_original_model(directory):
    """Load only the recorded local artifact; failure leaves rules operational.

    The digest pins the recorded bytes but does not establish authenticity.
    The supervisor owns the directory configuration; it is never renderer input.
    """
    if directory is None:
        return ModelRuntime()
    try:
        model = load_model(directory, MODEL_ID, trusted_local=True)
        payload = json.dumps(model.data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
        if not hmac.compare_digest(hashlib.sha256(payload).hexdigest(), MODEL_SHA256):
            raise ValueError('model does not match recorded freeze')
        return ModelRuntime(model)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        return ModelRuntime()


def main():
    parser = argparse.ArgumentParser(description='AegisFS local backend')
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--announce-port', action='store_true', help='bind first and announce the owned loopback port over stdout')
    parser.add_argument('--supervisor-tls', action='store_true', help='use ephemeral pinned TLS for supervised transport')
    parser.add_argument('--origin', action='append', default=[])
    parser.add_argument('--model-directory', type=Path)
    args = parser.parse_args()
    if not (0 <= args.port <= 65535 and (args.port != 0 or args.announce_port)) or not args.database.is_absolute() or (args.model_directory is not None and not args.model_directory.is_absolute()):
        parser.error('absolute database path and valid port required')
    # Supervisor generates a fresh cryptographic secret and passes it through a
    # private inherited pipe. The capability is never printed or logged.
    capability = sys.stdin.readline(257).rstrip('\r\n')
    if len(capability) < 43 or len(capability) > 256 or not capability.isascii():
        raise SystemExit('Invalid private bootstrap capability')
    if args.supervisor_tls and not args.announce_port:
        parser.error('supervisor TLS requires private port announcement')
    with tempfile.TemporaryDirectory(prefix='aegisfs-monitored-') as directory, secure_identity_directory() as identity:
        identifier = uuid4()
        root = TrustedFixtureRoot(Path(directory), root_id=identifier)
        app = create_app(database_path=args.database, roots={identifier: root}, capability=capability,
                         allowed_origins=tuple(args.origin), ml_runtime=load_original_model(args.model_directory))
        cert_pem, cert_path, key_path = create_ephemeral_certificate(identity) if args.supervisor_tls else (None, None, None)
        config = uvicorn.Config(app, host='127.0.0.1', port=args.port, access_log=False, proxy_headers=False,
                                ssl_certfile=str(cert_path) if cert_path else None, ssl_keyfile=str(key_path) if key_path else None,
                                ws_max_size=4096, timeout_graceful_shutdown=5, log_level='warning')
        server = uvicorn.Server(config)
        def control():
            while True:
                command = sys.stdin.readline(65)
                if not command or command.rstrip('\r\n') == 'shutdown':
                    server.should_exit = True
                    return
        Thread(target=control, name='aegisfs-supervisor-control', daemon=True).start()
        if args.announce_port:
            # Bind inside the owned child before announcing the port through its
            # inherited pipe. This avoids sending credentials to a process that
            # races a parent-side probe-and-release port reservation.
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                    listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                listener.bind(('127.0.0.1', args.port))
                listener.listen(128)
                announcement = f'AEGISFS_PORT={listener.getsockname()[1]}'
                if cert_pem:
                    announcement += ';CERT=' + base64.b64encode(cert_pem).decode('ascii')
                print(announcement, flush=True)
                server.run(sockets=[listener])
        else:
            server.run()


if __name__ == '__main__':
    main()
