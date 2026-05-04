# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ["linkam_t95_gui.py"],
    pathex=[],
    binaries=[],
    datas=[
        ("Flush-ETC-Lab-Logo-Transparent-Background-1024x242.png", "."),
        ("etc_lab_logo_display.png", "."),
        ("etc_lab_icon.ico", "."),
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
    [],
    exclude_binaries=True,
    name="ETC-Linkam-T95-FTIR600",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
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
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="ETC-Linkam-T95-FTIR600",
)
app = BUNDLE(
    coll,
    name="ETC-Linkam-T95-FTIR600.app",
    icon="etc_lab_icon.icns",
    bundle_identifier="edu.wisc.etclab.linkam-t95-ftir600",
    info_plist={
        "CFBundleName": "ETC Linkam T95 FTIR600",
        "CFBundleDisplayName": "ETC Linkam T95 FTIR600",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1.0.0",
        "NSHighResolutionCapable": True,
    },
)
