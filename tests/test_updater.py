"""Tests for WeldEngineAI update management, Ed25519 signing, zip safety, and /api/system endpoints."""

import base64
import hashlib
import json
import zipfile
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.updater import (
    ReleaseAsset,
    UpdateError,
    UpdateInfo,
    check_for_updates,
    compute_sha256,
    download_and_verify_update,
    extract_platform_asset,
    parse_sha256_text,
    safe_extract_zip,
    select_latest_release,
    verify_ed25519_signature,
    verify_sha256,
    version_key,
)
from tools.update_signing import main as signing_main

client = TestClient(app)


def test_version_key_and_release_selection():
    assert version_key("1.0.0") < version_key("1.0.1") < version_key("1.2.0")
    releases = [
        {"tag_name": "v2.0.0-rc1", "draft": False, "prerelease": True, "assets": []},
        {"tag_name": "v1.5.0", "draft": True, "prerelease": False, "assets": []},
        {"tag_name": "v1.1.0", "draft": False, "prerelease": False, "assets": []},
        {"tag_name": "v1.0.5", "draft": False, "prerelease": False, "assets": []},
    ]
    latest = select_latest_release(releases)
    assert latest["tag_name"] == "v1.1.0"


def test_extract_platform_asset_exact_and_version_boundary():
    rel = {
        "tag_name": "v1.2.0",
        "assets": [
            {"name": "WeldEngineAI-v1.2.0-Windows-x64-Portable.zip", "browser_download_url": "https://github.com/a.zip", "size": 100},
            {"name": "WeldEngineAI-v1.2.0-Windows-x64-Setup.exe", "browser_download_url": "https://github.com/a.exe", "size": 200},
            {"name": "WeldEngineAI-v1.2.0-macOS-arm64.dmg", "browser_download_url": "https://github.com/a.dmg", "size": 300},
            {"name": "WeldEngineAI-v1.2.0-macOS-arm64.dmg.sha256.txt", "browser_download_url": "https://github.com/a.sha", "size": 64},
        ],
    }
    win = extract_platform_asset(rel, "1.2.0", platform="win32")
    mac = extract_platform_asset(rel, "1.2.0", platform="darwin")
    assert win is not None and win.name.endswith("-Setup.exe")
    assert mac is not None and mac.name.endswith(".dmg")

    # Fallback must never select 1.2.00 when asking for 1.2.0
    mismatch = {
        "tag_name": "v1.2.0",
        "assets": [{"name": "WeldEngineAI-v1.2.00-macOS-arm64.dmg", "browser_download_url": "https://github.com/x.dmg", "size": 1}],
    }
    assert extract_platform_asset(mismatch, "1.2.0", platform="darwin") is None


def test_sha256_and_ed25519_signing_roundtrip_and_tamper(tmp_path, monkeypatch):
    pkg = tmp_path / "WeldEngineAI-v1.2.0-macOS-arm64.dmg"
    pkg.write_bytes(b"authentic-weldengine-binary-payload")
    expected_sha = hashlib.sha256(pkg.read_bytes()).hexdigest()
    assert compute_sha256(pkg) == expected_sha
    assert verify_sha256(pkg, expected_sha) == expected_sha
    assert parse_sha256_text(f"{expected_sha}  {pkg.name}\n", pkg.name) == expected_sha

    key_path = tmp_path / "signing.pem"
    assert signing_main(["generate", "--key", str(key_path)]) == 0
    assert signing_main(["sign", str(pkg), "--key", str(key_path)]) == 0

    sig_file = tmp_path / f"{pkg.name}.sig"
    sha_file = tmp_path / f"{pkg.name}.sha256.txt"
    assert sig_file.is_file() and sha_file.is_file()

    # Extract raw public key via cryptography to test verify
    from cryptography.hazmat.primitives import serialization
    priv = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    pub_b64 = base64.b64encode(
        priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    ).decode("ascii")

    verify_ed25519_signature(pkg, sig_file.read_bytes(), pub_b64)

    # Tampered artifact must fail
    pkg.write_bytes(b"tampered-payload")
    try:
        verify_ed25519_signature(pkg, sig_file.read_bytes(), pub_b64)
        raise AssertionError("Tampered artifact passed signature verification")
    except UpdateError:
        pass

    # Hybrid fail-closed policy when WPS_UPDATE_PUBKEY is set
    pkg.write_bytes(b"authentic-weldengine-binary-payload")
    monkeypatch.setenv("WPS_UPDATE_PUBKEY", pub_b64)
    info_no_sig = UpdateInfo(
        status="ok",
        current_version="1.0.0",
        latest_version="1.2.0",
        tag_name="v1.2.0",
        html_url="https://github.com/SLedgehammer-dev12/WeldEngineAI/releases",
        body="Notes",
        published_at="",
        asset=ReleaseAsset(pkg.name, f"https://github.com/{pkg.name}", pkg.stat().st_size),
        checksum_asset=ReleaseAsset(sha_file.name, f"https://github.com/{sha_file.name}", sha_file.stat().st_size),
        signature_asset=None,
        update_available=True,
        source_repository="SLedgehammer-dev12/WeldEngineAI",
    )
    file_map = {
        f"https://github.com/{pkg.name}": pkg.read_bytes(),
        f"https://github.com/{sha_file.name}": sha_file.read_bytes(),
        f"https://github.com/{sig_file.name}": sig_file.read_bytes(),
    }
    try:
        download_and_verify_update(info_no_sig, dest_dir=tmp_path / "out", byte_fetcher=lambda u, _t: file_map[u])
        raise AssertionError("Unsigned package should be rejected when WPS_UPDATE_PUBKEY is configured")
    except UpdateError:
        pass

    # With valid .sig asset present -> succeeds and reports signature_status == "verified"
    info_signed = UpdateInfo(
        **{**info_no_sig.__dict__, "signature_asset": ReleaseAsset(sig_file.name, f"https://github.com/{sig_file.name}", sig_file.stat().st_size)}
    )
    res = download_and_verify_update(info_signed, dest_dir=tmp_path / "out2", byte_fetcher=lambda u, _t: file_map[u])
    assert res.sha256_verified is True
    assert res.signature_status == "verified"


def test_safe_extract_zip_rejects_traversal(tmp_path):
    good_zip = tmp_path / "good.zip"
    with zipfile.ZipFile(good_zip, "w") as zf:
        zf.writestr("app/readme.txt", "ok")
    extracted = safe_extract_zip(good_zip, tmp_path / "extract_ok")
    assert len(extracted) == 1

    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../outside.txt", "boom")
    try:
        safe_extract_zip(evil_zip, tmp_path / "extract_fail")
        raise AssertionError("Path traversal ZIP should be rejected")
    except UpdateError:
        pass


def test_system_version_and_update_check_endpoints(monkeypatch):
    v_resp = client.get("/api/system/version")
    assert v_resp.status_code == 200
    assert v_resp.json()["app_name"] == "WeldEngineAI"

    mock_releases = json.loads(json.dumps([{
        "tag_name": "v9.9.9",
        "draft": False,
        "prerelease": False,
        "html_url": "https://github.com/SLedgehammer-dev12/WeldEngineAI/releases/tag/v9.9.9",
        "body": "Test release",
        "published_at": "2026-12-03T00:00:00Z",
        "assets": [
            {"name": "WeldEngineAI-v9.9.9-macOS-arm64.dmg", "browser_download_url": "https://github.com/x.dmg", "size": 1234},
            {"name": "WeldEngineAI-v9.9.9-Windows-x64-Setup.exe", "browser_download_url": "https://github.com/x.exe", "size": 1234},
        ],
    }]))
    info = check_for_updates(fetcher=lambda _u, _t: mock_releases)
    assert info.update_available is True
    assert info.latest_version == "9.9.9"

    monkeypatch.setattr("backend.routes.system.check_for_updates", lambda: info)
    u_resp = client.get("/api/system/update-check")
    assert u_resp.status_code == 200
    data = u_resp.json()
    assert data["status"] == "ok"
    assert data["update_available"] is True
    assert data["latest_version"] == "9.9.9"
