# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

project_dir = Path.cwd()
icone = project_dir / "assets" / "icone.ico"

block_cipher = None

a = Analysis(
    ["atualizar_solar.py"],
    pathex=[str(project_dir)],
    binaries=[],
    datas=[],
    hiddenimports=["solar.atualizador"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "streamlit",
        "plotly",
        "pandas",
        "numpy",
        "numpy_financial",
        "playwright",
        "cv2",
        "openpyxl",
        "reportlab",
        "pdfplumber",
        "anthropic",
        "altair",
        "pydeck",
        "scipy",
        "matplotlib",
        "PIL",
        "tkinter",
        "pytest",
    ],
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
    name="SolarAtualizador",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icone) if icone.exists() else None,
)
