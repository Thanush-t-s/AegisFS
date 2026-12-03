"""Build an unsigned per-user NSIS installer from the accepted Phase 7 bundle."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, os, shutil, subprocess, sys, time

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_MANIFEST = 'c7203fb0527fa95745c43498030e9c8ab83b6fb4735cb64cadd6fef145e14aaa'

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    if sys.platform != 'win32':
        raise RuntimeError('Windows required')
    started = time.monotonic()
    base = Path(os.environ['LOCALAPPDATA']) / 'AegisFS'
    accepted = base / 'phase6-build-20261203T170717Z'
    source = accepted / 'release' / 'win-unpacked'
    manifest_path = accepted / 'release-manifest.json'
    if sha(manifest_path) != EXPECTED_MANIFEST:
        raise RuntimeError('Accepted manifest identity mismatch')
    accepted_manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    actual = {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    if actual != set(accepted_manifest['files']):
        raise RuntimeError('Accepted bundle file list mismatch')
    for name, metadata in accepted_manifest['files'].items():
        file = source / name
        if file.stat().st_size != metadata['size'] or sha(file) != metadata['sha256']:
            raise RuntimeError('Accepted bundle mismatch: ' + name)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    root = base / ('phase8-release-' + stamp)
    root.mkdir(parents=True, exist_ok=False)
    packaged = root / 'audited-unpacked'
    shutil.copytree(source, packaged)
    shutil.copyfile(manifest_path, root / 'audited-bundle-manifest.json')
    # Only reviewed bundle files are removed; foreign files in the install
    # directory are never recursively deleted by this uninstaller.
    names = sorted(accepted_manifest['files'])
    if any(not name or name.startswith('/') or any(c in name for c in '$\"\r\n') or any(part in ('', '.', '..') for part in name.split('/')) for name in names):
        raise RuntimeError('Unsafe bundle path in manifest')
    directories = {str(Path(name).parent).replace('\\', '/') for name in names}
    directories.discard('.')
    directories |= {str(parent).replace('\\', '/') for d in list(directories) for parent in Path(d).parents if str(parent) != '.'}
    include = root / 'phase8-combined-installer.nsh'
    lines = [ (ROOT / 'packaging' / 'phase8-installer.nsh').read_text(encoding='ascii'),
              '!ifdef BUILD_UNINSTALLER', 'Function un.phase8_remove_failed',
              '  MessageBox MB_OK|MB_ICONSTOP "AegisFS could not remove an installed file. Close applications using it, then run the installer again to repair or retry removal. Your application data was not deleted."',
              '  SetErrorLevel 7', '  Abort', 'FunctionEnd', '!endif',
              '!macro customRemoveFiles', '  SetOutPath "$TEMP"' ]
    # Stop before registry removal when a listed file cannot be deleted. This
    # can leave a partial installation; repair/reinstall is required.
    for index, name in enumerate(names + ['uninstallerIcon.ico', 'Uninstall AegisFS.exe']):
        target = '$INSTDIR\\' + name.replace('/', '\\')
        label = 'phase8_remove_next_' + str(index)
        lines += ['  IfFileExists "' + target + '" 0 ' + label,
                  '  ClearErrors', '  Delete "' + target + '"',
                  '  IfErrors 0 ' + label, '  Call un.phase8_remove_failed', label + ':']
    for directory in sorted(directories, key=lambda d: (-d.count('/'), d)):
        lines.append('  RMDir "$INSTDIR\\' + directory.replace('/', '\\') + '"')
    lines += ['  RMDir "$INSTDIR"', '!macroend', '']
    include.write_text('\n'.join(lines), encoding='ascii')
    env = os.environ.copy()
    env.update(AEGISFS_NSIS_INCLUDE=str(include), AEGISFS_INSTALLER_OUTPUT=str(root / 'installer'),
               AEGISFS_PACKAGE_OUTPUT=str(root / 'unused'), AEGISFS_PACKAGE_STAGING=str(root / 'unused'),
               CSC_IDENTITY_AUTO_DISCOVERY='false')
    command = [str(ROOT / 'desktop' / 'node_modules' / '.bin' / 'electron-builder.cmd'),
               '--config', str(ROOT / 'packaging' / 'electron-builder-nsis.config.cjs'),
               '--prepackaged', str(packaged), '--win', 'nsis', '--x64', '--publish', 'never']
    print('+ electron-builder --prepackaged <verified copy> --win nsis --x64 --publish never', flush=True)
    subprocess.run(command, cwd=ROOT / 'desktop', env=env, check=True)
    installer = root / 'installer' / 'AegisFS-Setup-0.4.0-x64.exe'
    if not installer.is_file():
        raise RuntimeError('Versioned installer missing')
    alias = root / 'installer' / 'AegisFS-Setup.exe'
    shutil.copyfile(installer, alias)
    file_hash = sha(installer)
    if sha(alias) != file_hash:
        raise RuntimeError('Installer alias mismatch')
    elapsed = time.monotonic() - started
    release = {'schema_version':1, 'status':'unsigned internal demonstration', 'platform':'Windows x64',
               'installer':installer.name, 'installer_sha256':file_hash, 'installer_bytes':installer.stat().st_size,
               'source_manifest_sha256':EXPECTED_MANIFEST, 'duration_seconds':elapsed}
    (root / 'release-manifest.json').write_text(json.dumps(release,indent=2)+'\n',encoding='utf-8')
    (root / 'SHA256SUMS.txt').write_text(f'{file_hash}  {installer.name}\n{file_hash}  {alias.name}\n',encoding='ascii')
    print('RELEASE:',root,'bytes:',installer.stat().st_size,'seconds:',round(elapsed,2),'sha256:',file_hash,flush=True)

if __name__ == '__main__':
    main()
