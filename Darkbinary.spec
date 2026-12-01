# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('VERSION', '.'), ('LICENSE', '.')]
binaries = []
hiddenimports = [
    'app',
    'app.themes',
    'app.updater',
    'app.net',
    'app.net.adapters',
    'app.net.health',
    'app.net.routes',
    'app.net.privilege',
    'app.storage',
    'app.storage.settings',
    'app.ui',
    'app.ui.main_window',
    'customtkinter',
]
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]
binaries += tmp_ret[1]
hiddenimports += tmp_ret[2]

a = Analysis(
    ['darkbinary_app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch',
        'torchvision',
        'torchaudio',
        'tensorflow',
        'onnxruntime',
        'pandas',
        'scipy',
        'matplotlib',
        'cv2',
        'sklearn',
        'IPython',
        'notebook',
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Darkbinary',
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
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Darkbinary',
)
