# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_all

base_prefix = sys.base_prefix
py_dll_dir = os.path.join(base_prefix, 'DLLs')
tcl_root = os.path.join(base_prefix, 'tcl')

datas = []
binaries = []
hiddenimports = []

datas += collect_data_files('customtkinter')
datas += collect_data_files('imageio_ffmpeg')
tmp_ret = collect_all('yt_dlp')
datas += tmp_ret[0]
binaries += tmp_ret[1]
hiddenimports += tmp_ret[2]

# PyInstaller runtime hook pyi_rth__tkinter expects these two folders.
tcl_data = os.path.join(tcl_root, 'tcl8.6')
tk_data = os.path.join(tcl_root, 'tk8.6')
tkinter_pkg = os.path.join(base_prefix, 'Lib', 'tkinter')
if os.path.isdir(tcl_data):
    datas.append((tcl_data, '_tcl_data'))
if os.path.isdir(tk_data):
    datas.append((tk_data, '_tk_data'))
if os.path.isdir(tkinter_pkg):
    datas.append((tkinter_pkg, 'tkinter'))

for dll_name in ('_tkinter.pyd', 'tcl86t.dll', 'tk86t.dll'):
    dll_path = os.path.join(py_dll_dir, dll_name)
    if os.path.exists(dll_path):
        binaries.append((dll_path, '.'))

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['pyi_rth_tk.py'],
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
    exclude_binaries=False,
    name='YouTubeDownloader',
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
)
