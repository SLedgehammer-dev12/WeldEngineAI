"""Merkezi uygulama sürümü ve PyInstaller/yerel çalışma dizini çözücüleri."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "WeldEngineAI"
APP_VERSION = "1.1.0"

# GitHub Releases & Update Metadata
GITHUB_OWNER = "SLedgehammer-dev12"
GITHUB_REPO = "WeldEngineAI"
RELEASE_TAG_PREFIX = "v"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"
RELEASE_ASSET_TEMPLATE_WINDOWS = f"{APP_NAME}-v{{version}}-Windows-x64-Portable.zip"
RELEASE_ASSET_TEMPLATE_WINDOWS_EXE = f"{APP_NAME}-v{{version}}-Windows-x64-Setup.exe"
RELEASE_ASSET_TEMPLATE_MACOS = f"{APP_NAME}-v{{version}}-macOS-arm64.dmg"
# Ed25519 public key (base64, 32-byte raw). Boş iken SHA-256 doğrulanır; anahtar
# tanımlandığında veya WPS_UPDATE_PUBKEY ayarlandığında .sig imzası zorunlu olur.
UPDATE_SIGNING_PUBLIC_KEY = ""


def is_frozen() -> bool:
    """PyInstaller paketli çalışma zamanında True döner."""
    return bool(getattr(sys, "frozen", False))


def get_resource_root() -> Path:
    """Salt-okunur varlıkların (static/, backend/fonts/, migrations/) kök dizini."""
    meipass = getattr(sys, "_MEIPASS", None)
    if is_frozen() and meipass:
        return Path(meipass).resolve()
    return Path(__file__).resolve().parent.parent


def get_user_data_dir() -> Path:
    """Kullanıcıya yazılabilir kalıcı veri dizini (DB, yüklenen belgeler, loglar)."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA")
        root = Path(local_app) if local_app else Path.home() / "AppData" / "Local"
        return root / APP_NAME
    return Path.home() / ".local" / "share" / APP_NAME
