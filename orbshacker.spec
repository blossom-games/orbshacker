# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for orbshacker.

Build modes:
  pyinstaller orbshacker.spec                           # --onedir (default, faster startup)
  pyinstaller orbshacker.spec --distpath dist           # custom output dir

For --onefile (single exe, slower startup):
  pyinstaller --onefile orbshacker.spec

For --noconsole (no terminal window):
  Modify the EXE block below: console=False
"""
from PyInstaller.utils.hooks import collect_all, collect_data_files
import os

# ── Collect all orbshacker package data ──────────────────────────────────────
datas = [('settings.py', '.')]
binaries = []
hiddenimports = []

# Collect all submodules and data from orbshacker package
tmp_ret = collect_all('orbshacker')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# Explicitly collect customtkinter assets (fonts, themes, images)
ctk_datas = collect_data_files('customtkinter')
datas += ctk_datas

# ── Ensure all orbshacker submodules are included ────────────────────────────
hiddenimports += [
    'orbshacker.gui',
    'orbshacker.gui_pages',
    'orbshacker.main',
    'orbshacker.ui',
    'orbshacker.faker',
    'orbshacker.discord_db',
    'orbshacker.steam',
    'orbshacker.timer',
    'orbshacker.net',
    'orbshacker.errors',
    'orbshacker.updater',
    'orbshacker.config',
    'orbshacker._entry',
]

# ── Analysis ─────────────────────────────────────────────────────────────────
a = Analysis(
    ['orbshacker.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name='orbshacker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,        # Set to False for --noconsole (no terminal window)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico' if os.path.isfile('icon.ico') else None,
)
