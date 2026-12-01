# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec：KB Card Viewer（macOS .app）
import os

HERE = os.path.abspath(os.path.dirname(os.path.abspath(SPEC)))
SRC = os.path.abspath(os.path.join(HERE, '..'))

a = Analysis(
    [os.path.join(SRC, 'cardview.py')],
    pathex=[SRC, os.path.join(SRC, '..', 'kb')],
    binaries=[],
    datas=[],
    hiddenimports=['yaml', 'build', 'kbcli.loader', 'kbcli.overlay', 'kbcli.events', 'kbcli.markdown', 'jsonschema'],
    hookspath=[],
    runtime_hooks=[],
    excludes=['tkinter', 'unittest', 'pydoc', 'doctest'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='cardview',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='cardview')
app = BUNDLE(
    coll,
    name='KB Card Viewer.app',
    icon=None,
    bundle_identifier='com.jd.kb.cardviewer',
    info_plist={
        'CFBundleName': 'KB Card Viewer',
        'CFBundleDisplayName': 'KB Card Viewer',
        'CFBundleShortVersionString': '0.2.0',
        'CFBundleVersion': '0.2.0',
        'LSMinimumSystemVersion': '10.13.0',
        'NSHighResolutionCapable': True,
        'LSApplicationCategoryType': 'public.app-category.developer-tools',
        'NSHumanReadableCopyright': 'Internal knowledge base viewer (unsigned build)',
    },
)
