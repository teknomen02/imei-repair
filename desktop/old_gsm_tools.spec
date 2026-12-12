# -*- mode: python -*-

from PyInstaller.utils.hooks import collect_all


block_cipher = None
panda_datas, panda_binaries, panda_hiddenimports = collect_all("panda3d")
direct_datas, direct_binaries, direct_hiddenimports = collect_all("direct")
datas = panda_datas + direct_datas + [("assets/old_gsm_tools.ico", "assets")]
binaries = panda_binaries + direct_binaries
hiddenimports = panda_hiddenimports + direct_hiddenimports

a = Analysis(
    ["launcher.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="OLD GSM Tools",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon="assets/old_gsm_tools.ico",
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
