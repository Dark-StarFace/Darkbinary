# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('VERSION', '.'), ('LICENSE', '.'), ('assets', 'assets')]
binaries = []
hiddenimports = [
    'app',
    'app.themes',
    'app.updater',
    'app.i18n',
    'app.providers',
    'app.profiles',
    'app.startup',
    'app.export_log',
    'app.net',
    'app.net.adapters',
    'app.net.health',
    'app.net.routes',
    'app.net.privilege',
    'app.net.isp_detect',
    'app.net.score',
    'app.net.failover',
    'app.net.audit',
    'app.net.health_history',
    'app.net.speedcheck',
    'app.shortcuts',
    'app.storage',
    'app.storage.settings',
    'app.ui',
    'app.ui.main_window',
    'app.ui.sparkline',
    'customtkinter',
    'PIL',
    'pystray',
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
    icon=['assets/app_icon.ico'],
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
