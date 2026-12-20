# -*- mode: python ; coding: utf-8 -*-


from pathlib import Path
import sys

root = Path(SPECPATH)
sys.path.insert(0, str(root))
from bundle import assemble

desktop = Path(workpath) / 'okbsp_desktop.py'
desktop.parent.mkdir(parents=True, exist_ok=True)
desktop.write_bytes(assemble())

a = Analysis(
    [str(desktop)],
    pathex=[str(root)],
    binaries=[],
    datas=[('OKBSP.ico', '.'), ('cat32.png', '.'), ('cat40.png', '.'), ('cat44.png', '.'), ('cat48.png', '.'), ('cat52.png', '.'), ('cat56.png', '.'), ('cat60.png', '.'), ('cat64.png', '.'), ('cat68.png', '.'), ('cat72.png', '.'), ('cat80.png', '.'), ('cat88.png', '.')],
    hiddenimports=['win32timezone'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='OKBSP',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['OKBSP.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='OKBSP',
)
