# PyInstaller one-directory, console subsystem is required for inherited pipes.
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules('uvicorn.loops') + collect_submodules('uvicorn.protocols') + collect_submodules('uvicorn.lifespan') + ['win32api', 'win32security', 'win32file', 'pywintypes', 'ntsecuritycon']
a = Analysis([str(Path(SPECPATH) / 'backend_entry.py')], pathex=[str(Path(SPECPATH).parent)], hiddenimports=hidden,
             excludes=['pytest', 'test'], noarchive=False)
# Exclude known test extension and source-only build templates from the release.
a.binaries = [entry for entry in a.binaries if '_multiarray_tests.' not in entry[0]]
a.datas = [entry for entry in a.datas if not entry[0].endswith(('.lib', '.pyx.tp', '.pxd.tp'))]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='AegisFS-backend', console=True, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='backend')
