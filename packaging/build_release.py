"""Build an unsigned Windows directory bundle from reviewed local inputs."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.server import MODEL_ID, load_original_model
from backend.app.historical_benchmarks import DIGESTS, _summary, _phase5_summary


def run(args, cwd=ROOT, env=None):
    print('+', ' '.join(map(str, args)), flush=True)
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True)


def main():
    start = time.monotonic()
    if sys.platform != 'win32' or sys.version_info[:2] != (3, 12):
        raise RuntimeError('Windows x64 and Python 3.12 required')
    import platform
    if platform.machine().lower() not in ('amd64', 'x86_64'):
        raise RuntimeError('x64 required')
    from importlib.metadata import version
    run([sys.executable, '-m', 'pip', 'check'])
    for line in (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines():
        line = line.split(';', 1)[0].strip()
        if line and not line.startswith('#'):
            name, expected_version = line.split('==')
            if version(name) != expected_version:
                raise RuntimeError('Runtime dependency mismatch: ' + name)
    node_version = subprocess.check_output(['node', '--version'], text=True).strip()
    if not node_version.startswith('v24.'):
        raise RuntimeError('Node 24 required')
    package = json.loads((ROOT / 'desktop' / 'node_modules' / 'electron' / 'package.json').read_text(encoding='utf-8'))
    builder = json.loads((ROOT / 'desktop' / 'node_modules' / 'electron-builder' / 'package.json').read_text(encoding='utf-8'))
    if package['version'] != '45.6.0' or builder['version'] != '26.18.1':
        raise RuntimeError('Electron packaging dependency mismatch')
    if version('pyinstaller') != '6.22.3' or version('pyinstaller-hooks-contrib') != '2026.10':
        raise RuntimeError('Unexpected packaging dependencies')
    root = Path(os.environ['LOCALAPPDATA']) / 'AegisFS'
    source = root / 'phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77'
    model = load_original_model(source)
    if model.model is None:
        raise RuntimeError('Original model unavailable or wrong digest')
    _summary(source, DIGESTS)
    result = ROOT / 'benchmarks' / 'phase5' / 'results.json'
    expected = 'a033127d0b2f7711e132c4d2542c5582729676235f0d9fa8484aeef6203c957e'
    if hashlib.sha256(result.read_bytes()).hexdigest() != expected:
        raise RuntimeError('Phase 5 result mismatch')
    _phase5_summary(result)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    build = root / ('phase6-build-' + stamp)
    build.mkdir(parents=True, exist_ok=False)
    stage = build / 'stage'
    (stage / 'model').mkdir(parents=True)
    (stage / 'release-data' / 'phase2b').mkdir(parents=True)
    shutil.copyfile(source / (MODEL_ID + '.json'), stage / 'model' / (MODEL_ID + '.json'))
    for name in DIGESTS:
        shutil.copyfile(source / name, stage / 'release-data' / 'phase2b' / name)
    shutil.copyfile(result, stage / 'release-data' / 'phase5-results.json')
    timings = ROOT / 'packaging' / 'phase2b-timings.md'
    if hashlib.sha256(timings.read_bytes()).hexdigest() != '1516003d308bd7bd6f3e8479c655e5174abe743c07ecf7117ffdc7f4a1dcc898':
        raise RuntimeError('Timing record mismatch')
    shutil.copyfile(timings, stage / 'release-data' / 'timings.md')
    # Include declared package licenses and an inventory, without copying data or tests.
    from importlib.metadata import distributions
    notice_dir = stage / 'notices'
    notice_dir.mkdir()
    notices = ['AegisFS third-party notices; package versions and bundled license texts.']
    inventory = []
    for dist in sorted(distributions(), key=lambda d: d.metadata.get('Name', '').lower()):
        name = dist.metadata.get('Name', 'unknown')
        inventory.append({'name': name, 'version': dist.version})
        notices.append('\n## ' + name + ' ' + dist.version + '\n')
        license_files = [entry for entry in (dist.files or []) if '.dist-info/licenses/' in str(entry).replace('\\', '/') or str(entry).endswith(('.dist-info/LICENSE', '.dist-info/LICENSE.txt'))]
        if license_files:
            for entry in license_files:
                try:
                    notices.append(Path(dist.locate_file(entry)).read_text(encoding='utf-8', errors='replace'))
                except OSError:
                    notices.append('License file unavailable: ' + str(entry))
        else:
            notices.append(dist.metadata.get('License') or 'See upstream package metadata.')
    notices.append('\n## ws 8.23.1\n' + (ROOT / 'desktop' / 'node_modules' / 'ws' / 'LICENSE').read_text(encoding='utf-8'))
    (notice_dir / 'THIRD_PARTY_NOTICES.txt').write_text('\n'.join(notices), encoding='utf-8')
    (notice_dir / 'python-dependencies.json').write_text(json.dumps(inventory, indent=2)+'\n', encoding='utf-8')
    run(['npm.cmd', 'run', 'build'], ROOT / 'frontend')
    run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--distpath', stage, '--workpath', build / 'work', ROOT / 'packaging' / 'backend.spec'])
    if not (stage / 'backend' / 'AegisFS-backend.exe').is_file():
        raise RuntimeError('Backend executable missing')
    env = os.environ.copy()
    env.update(AEGISFS_PACKAGE_STAGING=str(stage), AEGISFS_PACKAGE_OUTPUT=str(build / 'release'), CSC_IDENTITY_AUTO_DISCOVERY='false')
    run([ROOT / 'desktop' / 'node_modules' / '.bin' / 'electron-builder.cmd', '--config', 'electron-builder.config.cjs', '--win', 'dir', '--x64', '--publish', 'never'], ROOT / 'desktop', env)
    app = build / 'release' / 'win-unpacked'
    exe = app / 'AegisFS.exe'
    if not exe.is_file():
        raise RuntimeError('AegisFS.exe missing')
    files = {}
    forbidden = [os.environ['USERPROFILE'].encode().lower(), b'-----begin private key-----', b'-----begin rsa private key-----']
    for p in sorted(app.rglob('*')):
        if p.is_file():
            with p.open('rb') as source_file:
                tail = b''
                while chunk := source_file.read(1024 * 1024):
                    data = (tail + chunk).lower()
                    if any(marker in data for marker in forbidden):
                        raise RuntimeError('Release hygiene marker found in ' + p.relative_to(app).as_posix())
                    tail = data[-512:]
            files[p.relative_to(app).as_posix()] = {'size': p.stat().st_size, 'sha256': hashlib.file_digest(p.open('rb'), 'sha256').hexdigest()}
    manifest = {'schema_version': 1, 'signing': 'unsigned internal research prototype', 'platform': 'Windows x64', 'seconds': time.monotonic()-start, 'files': files}
    (build / 'release-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print('BUILD:', build, 'seconds:', manifest['seconds'], 'bytes:', sum(v['size'] for v in files.values()), flush=True)

if __name__ == '__main__':
    main()
