# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

codeintel_datas = [
    ('codeintel/web/static', 'codeintel/web/static')
]

hidden_imports = (
    collect_submodules('codeintel') +
    collect_submodules('tree_sitter') +
    collect_submodules('tree_sitter_typescript') +
    collect_submodules('tree_sitter_javascript') +
    collect_submodules('dulwich') +
    collect_submodules('networkx') +
    collect_submodules('sklearn') +
    collect_submodules('fastapi') +
    collect_submodules('uvicorn') +
    ['tkinter', 'tkinter.ttk', 'tkinter.filedialog', 'tkinter.messagebox']
)

a = Analysis(
    ['codeintel/desktop/app.py'],
    pathex=['.'],
    binaries=[],
    datas=codeintel_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['IPython', 'notebook', 'matplotlib'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='CodeIntel',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # Windowed GUI application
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
    upx=True,
    upx_exclude=[],
    name='CodeIntel',
)

