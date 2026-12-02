# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for WeldEngineAI (Windows x64 + macOS Apple Silicon arm64)."""

from __future__ import annotations

import pathlib
import platform
import re
import subprocess
import sys

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = pathlib.Path(SPECPATH).resolve()
ver_text = (ROOT / "backend" / "version.py").read_text(encoding="utf-8")
m_ver = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', ver_text, re.M)
APP_VERSION = m_ver.group(1) if m_ver else "1.0.0"


def _target_arch():
    if sys.platform != "darwin":
        return None
    try:
        completed = subprocess.run(
            ["lipo", "-archs", sys.executable],
            capture_output=True,
            text=True,
            check=False,
        )
        archs = set(completed.stdout.split())
    except OSError:
        archs = set()
    if "arm64" in archs or platform.machine().lower() == "arm64":
        return "arm64"
    return None


binaries = []
datas = [
    (str(ROOT / "static"), "static"),
    (str(ROOT / "backend" / "fonts"), "backend/fonts"),
    (str(ROOT / "alembic.ini"), "."),
    (str(ROOT / "migrations"), "migrations"),
]

icon_png = ROOT / "assets" / "icons" / "WeldEngineAI-256.png"
if icon_png.is_file():
    datas.append((str(icon_png), "assets/icons"))

for pkg in ("reportlab", "certifi"):
    try:
        datas += collect_data_files(pkg)
    except Exception:
        pass

hiddenimports = (
    collect_submodules("backend")
    + collect_submodules("uvicorn")
    + collect_submodules("fastapi")
    + collect_submodules("starlette")
    + collect_submodules("pydantic")
    + collect_submodules("pydantic_core")
    + collect_submodules("anyio")
    + collect_submodules("h11")
    + collect_submodules("sqlalchemy")
    + collect_submodules("alembic")
    + [
        "mako",
        "mako.template",
        "multipart",
        "python_multipart",
        "openpyxl",
        "reportlab",
    ]
)

for pkg in ("reportlab",):
    try:
        pkg_datas, pkg_bins, pkg_hidden = collect_all(pkg)
        datas += pkg_datas
        binaries += pkg_bins
        hiddenimports += pkg_hidden
    except Exception:
        pass

a = Analysis(
    [str(ROOT / "run_app.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=list(dict.fromkeys(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

if sys.platform == "win32":
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="WeldEngineAI",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        icon=str(ROOT / "assets" / "icons" / "WeldEngineAI.ico"),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=False,
        name="WeldEngineAI",
    )
elif sys.platform == "darwin":
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=f"WeldEngineAI-v{APP_VERSION}",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        target_arch=_target_arch(),
        icon=str(ROOT / "assets" / "icons" / "WeldEngineAI.icns"),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=False,
        name=f"WeldEngineAI-v{APP_VERSION}-macOS",
    )
    app = BUNDLE(
        coll,
        name=f"WeldEngineAI v{APP_VERSION}.app",
        icon=str(ROOT / "assets" / "icons" / "WeldEngineAI.icns"),
        bundle_identifier="com.sledgehammer.weldengineai",
        info_plist={
            "CFBundleName": "WeldEngineAI",
            "CFBundleDisplayName": f"WeldEngineAI v{APP_VERSION}",
            "CFBundleShortVersionString": APP_VERSION,
            "CFBundleVersion": APP_VERSION,
            "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True,
            "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
        },
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        [],
        name=f"WeldEngineAI-v{APP_VERSION}-Linux-x64",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=True,
    )
