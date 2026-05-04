# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['linkam_t95_gui.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('Flush-ETC-Lab-Logo-Transparent-Background-1024x242.png', '.'),
        ('etc_lab_logo_display.png', '.'),
        ('etc_lab_icon.ico', '.'),
    ],
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='ETC-Linkam-T95-FTIR600',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['etc_lab_icon.ico'],
)
