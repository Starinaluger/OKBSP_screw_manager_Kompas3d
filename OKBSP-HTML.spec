# -*- mode: python ; coding: utf-8 -*-
# Окно на HTML. Сборка: py -3.9 -m PyInstaller OKBSP-HTML.spec --distpath dist\v4.0 --workpath build\v4.0
# OKBSP_CONSOLE=1 собирает такую же программу с консолью, для проверки.
import os
from pathlib import Path

root = Path(SPECPATH)

a = Analysis(
    [str(root / 'web' / 'web_app.py')],
    pathex=[str(root / 'web'), str(root)],
    binaries=[],
    datas=[('OKBSP.ico', '.'), ('cat64.png', '.'), ('web/page', 'page')],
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
    console=os.environ.get('OKBSP_CONSOLE') == '1',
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
