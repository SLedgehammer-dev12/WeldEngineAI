"""
WeldEngineAI Güncelleme Yönetimi Servisi (HYDRO updater mimarisinden uyarlanmıştır).

Özellikler:
- GitHub Releases API üzerinden kararlı sürüm kontrolü (draft/prerelease hariç)
- Tam sürüm belirteci eşleştirmeli platform artefakt seçimi (.exe / .zip / .dmg)
- İndirme sırasında SSRF koruması (yalnızca GitHub release host'ları)
- Zorunlu SHA-256 bütünlük doğrulaması (.sha256.txt / .sha256 / SHA256SUMS)
- Hibrit Ed25519 (.sig) imza politikası:
  * UPDATE_SIGNING_PUBLIC_KEY veya WPS_UPDATE_PUBKEY tanımlıysa imza ZORUNLUDUR (fail-closed).
  * Anahtar henüz tanımlı değilse SHA-256 doğrulaması yapılır ve imzasız uyarı döner.
- Zip-bomb ve path-traversal korumalı güvenli zip açma (safe_extract_zip)
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any, Callable, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zipfile

from backend.version import (
    APP_NAME,
    APP_VERSION,
    GITHUB_OWNER,
    GITHUB_REPO,
    RELEASE_ASSET_TEMPLATE_MACOS,
    RELEASE_ASSET_TEMPLATE_WINDOWS,
    RELEASE_ASSET_TEMPLATE_WINDOWS_EXE,
    RELEASE_TAG_PREFIX,
    RELEASES_PAGE_URL,
    UPDATE_SIGNING_PUBLIC_KEY,
    get_user_data_dir,
    is_frozen,
)

DEFAULT_TIMEOUT_SECONDS = 8
MAX_EXTRACTED_BYTES = 512 * 1024 * 1024
MAX_EXTRACTED_FILES = 5000
MAX_COMPRESSION_RATIO = 200

SIGNATURE_ENV_PUBKEY = "WPS_UPDATE_PUBKEY"
SIGNATURE_ENV_ALLOW_UNSIGNED = "WPS_ALLOW_UNSIGNED_UPDATE"
SIGNATURE_BYTES = 64
PUBLIC_KEY_BYTES = 32
_ALLOWED_DOWNLOAD_HOSTS = {
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "github-releases.githubusercontent.com",
}


class UpdateError(RuntimeError):
    """Güncelleme kontrolü / doğrulama sırasında kullanıcıya sunulabilir hata."""


@dataclass(frozen=True)
class ReleaseAsset:
    name: str
    download_url: str
    size: int


@dataclass(frozen=True)
class UpdateInfo:
    status: str  # "ok" | "no_releases" | "offline"
    current_version: str
    latest_version: str
    tag_name: str
    html_url: str
    body: str
    published_at: str
    asset: Optional[ReleaseAsset]
    checksum_asset: Optional[ReleaseAsset]
    signature_asset: Optional[ReleaseAsset]
    update_available: bool
    source_repository: str
    error_message: Optional[str] = None


@dataclass(frozen=True)
class DownloadResult:
    file_path: str
    file_name: str
    size_bytes: int
    sha256: str
    sha256_verified: bool
    signature_status: str  # "verified" | "unsigned_no_key" | "unsigned_allowed"
    can_self_update: bool
    message: str


def version_key(version: str) -> tuple[int, ...]:
    parts = str(version or "0.0.0").strip().split(".")
    nums: list[int] = []
    for part in parts:
        digits = "".join(ch for ch in part if ch.isdigit())
        nums.append(int(digits) if digits else 0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def version_from_tag(tag_name: str) -> str:
    norm = str(tag_name or "").strip()
    if norm.startswith(RELEASE_TAG_PREFIX):
        return norm[len(RELEASE_TAG_PREFIX):]
    if norm.startswith("v"):
        return norm[1:]
    return norm


def _matches_project_release(release: Dict[str, Any]) -> bool:
    tag = str(release.get("tag_name") or "")
    if tag.startswith(RELEASE_TAG_PREFIX) or any(ch.isdigit() for ch in tag):
        return True
    prefix = f"{APP_NAME}-"
    return any(str(a.get("name") or "").startswith(prefix) for a in release.get("assets", []))


def select_latest_release(releases: list[Dict[str, Any]]) -> Dict[str, Any]:
    candidates = [
        r for r in releases
        if not r.get("draft") and not r.get("prerelease") and _matches_project_release(r)
    ]
    if not candidates:
        raise UpdateError("Yayınlanmış kararlı sürüm bulunamadı.")
    return max(candidates, key=lambda r: version_key(version_from_tag(str(r.get("tag_name") or ""))))


def _asset_name_mentions_version(asset_name: str, version: str) -> bool:
    pattern = rf"(?<![\d.])v?{re.escape(version)}(?![\d.])"
    return re.search(pattern, asset_name, flags=re.IGNORECASE) is not None


def _expected_asset_names(version: str, platform: str) -> tuple[str, ...]:
    if platform.startswith("darwin"):
        return (RELEASE_ASSET_TEMPLATE_MACOS.format(version=version),)
    return (
        RELEASE_ASSET_TEMPLATE_WINDOWS_EXE.format(version=version),
        RELEASE_ASSET_TEMPLATE_WINDOWS.format(version=version),
    )


def _all_release_assets(release: Dict[str, Any]) -> list[ReleaseAsset]:
    out: list[ReleaseAsset] = []
    for a in release.get("assets", []):
        out.append(ReleaseAsset(
            name=str(a.get("name") or ""),
            download_url=str(a.get("browser_download_url") or ""),
            size=int(a.get("size") or 0),
        ))
    return out


def extract_platform_asset(
    release: Dict[str, Any],
    version: str,
    platform: Optional[str] = None,
) -> Optional[ReleaseAsset]:
    current_platform = platform or sys.platform
    assets = _all_release_assets(release)
    if not assets:
        return None

    # Sadece kurulum paketlerini aday yap (.sha256.txt / .sig hariç)
    installers = [
        a for a in assets
        if a.name.lower().endswith((".exe", ".zip", ".dmg"))
    ]
    for exp in _expected_asset_names(version, current_platform):
        for a in installers:
            if a.name.casefold() == exp.casefold():
                return a

    allowed_ext = (".dmg",) if current_platform.startswith("darwin") else (".exe", ".zip")
    for a in installers:
        if a.name.lower().endswith(allowed_ext) and _asset_name_mentions_version(a.name, version):
            return a
    return None


def find_companion_asset(
    release: Dict[str, Any],
    primary_asset: Optional[ReleaseAsset],
    kind: str,
) -> Optional[ReleaseAsset]:
    assets = _all_release_assets(release)
    if not assets:
        return None
    if kind == "checksum":
        if primary_asset:
            targets = (
                f"{primary_asset.name}.sha256.txt".casefold(),
                f"{primary_asset.name}.sha256".casefold(),
            )
            for t in targets:
                for a in assets:
                    if a.name.casefold() == t:
                        return a
        for a in assets:
            if a.name.casefold() in ("sha256sums", "sha256sums.txt"):
                return a
        return None
    if kind == "signature" and primary_asset:
        targets = (
            f"{primary_asset.name}.sig".casefold(),
            f"{primary_asset.name}.minisig".casefold(),
        )
        for t in targets:
            for a in assets:
                if a.name.casefold() == t:
                    return a
    return None


def resolve_signature_policy() -> tuple[Optional[str], bool]:
    """(public_key_b64, signature_required) döner."""
    env_key = os.environ.get(SIGNATURE_ENV_PUBKEY, "").strip()
    pubkey = env_key or str(UPDATE_SIGNING_PUBLIC_KEY or "").strip()
    allow_unsigned = os.environ.get(SIGNATURE_ENV_ALLOW_UNSIGNED, "").strip().lower() in {"1", "true", "yes"}
    return (pubkey or None), bool(pubkey and not allow_unsigned)


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def parse_sha256_text(text: str, asset_name: Optional[str] = None) -> Optional[str]:
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
    for ln in lines:
        parts = ln.split()
        digest = parts[0].lower()
        if re.fullmatch(r"[0-9a-f]{64}", digest):
            if asset_name and len(parts) > 1:
                fname = parts[-1].lstrip("*").rsplit("/", 1)[-1]
                if fname.casefold() != asset_name.casefold():
                    continue
            return digest
    if len(lines) == 1:
        cand = lines[0].split()[0].lower()
        if re.fullmatch(r"[0-9a-f]{64}", cand):
            return cand
    return None


def verify_sha256(file_path: Path, expected_hex: str) -> str:
    actual = compute_sha256(file_path)
    if not hmac.compare_digest(actual, expected_hex.strip().lower()):
        raise UpdateError(
            f"SHA-256 doğrulaması başarısız (beklenen: {expected_hex[:12]}..., gerçek: {actual[:12]}...)."
        )
    return actual


def _decode_signature_bytes(raw: bytes) -> bytes:
    if len(raw) == SIGNATURE_BYTES:
        return raw
    stripped = raw.strip()
    try:
        decoded = base64.b64decode(stripped, validate=True)
    except (ValueError, TypeError) as exc:
        raise UpdateError("İmza dosyası (.sig) geçersiz base64 formatında.") from exc
    if len(decoded) != SIGNATURE_BYTES:
        raise UpdateError(f"İmza boyutu {SIGNATURE_BYTES} bayt olmalıdır.")
    return decoded


def verify_ed25519_signature(artifact_path: Path, sig_raw: bytes, public_key_b64: str) -> None:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise UpdateError("İmza doğrulaması için 'cryptography' paketi gereklidir.") from exc

    try:
        pub_raw = base64.b64decode("".join(public_key_b64.split()), validate=True)
    except (ValueError, TypeError) as exc:
        raise UpdateError("Güncelleme public key değeri geçersiz base64 formatında.") from exc
    if len(pub_raw) != PUBLIC_KEY_BYTES:
        raise UpdateError(f"Public key {PUBLIC_KEY_BYTES} baytlık Ed25519 anahtarı olmalıdır.")

    sig_bytes = _decode_signature_bytes(sig_raw)
    pub = Ed25519PublicKey.from_public_bytes(pub_raw)
    try:
        pub.verify(sig_bytes, artifact_path.read_bytes())
    except InvalidSignature as exc:
        raise UpdateError("Güncelleme paketinin Ed25519 dijital imzası geçersiz! Kurulum iptal edildi.") from exc


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> list[Path]:
    """Path traversal ve zip-bomb korumalı güvenli ZIP açma."""
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    total_size = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_EXTRACTED_FILES:
            raise UpdateError(f"ZIP dosya sayısı sınırı aşıldı ({len(infos)} > {MAX_EXTRACTED_FILES}).")
        for info in infos:
            # Symlink koruması
            if stat.S_ISLNK((info.external_attr >> 16) & 0xFFFF):
                raise UpdateError(f"Güvenlik: ZIP içindeki sembolik link reddedildi ({info.filename}).")
            rel = Path(info.filename)
            if rel.is_absolute() or ".." in rel.parts:
                raise UpdateError(f"Güvenlik: ZIP içinde güvensiz yol tespit edildi ({info.filename}).")
            target = (dest_root / rel).resolve()
            if target != dest_root and dest_root not in target.parents:
                raise UpdateError(f"Güvenlik: hedef dizin dışına taşan yol ({info.filename}).")

            total_size += max(0, info.file_size)
            if total_size > MAX_EXTRACTED_BYTES:
                raise UpdateError("Güvenlik: açılan toplam boyut 512 MB sınırını aşıyor (zip-bomb koruması).")
            if info.compress_size > 0 and (info.file_size / info.compress_size) > MAX_COMPRESSION_RATIO:
                raise UpdateError("Güvenlik: anormal sıkıştırma oranı tespit edildi (zip-bomb koruması).")

        for info in infos:
            target = (dest_root / info.filename).resolve()
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, target.open("wb") as dst:
                    dst.write(src.read())
                extracted.append(target)
    return extracted


def _validate_download_url(url: str) -> str:
    parsed = urlparse(str(url or "").strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in _ALLOWED_DOWNLOAD_HOSTS:
        raise UpdateError(f"Güvenlik: yetkisiz indirme adresi reddedildi ({host or url}).")
    return str(url)


def _fetch_json(url: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> Any:
    req = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{APP_NAME}/{APP_VERSION}",
        },
    )
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_bytes(url: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> bytes:
    _validate_download_url(url)
    req = Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def check_for_updates(
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    platform: Optional[str] = None,
    fetcher: Optional[Callable[[str, int], Any]] = None,
) -> UpdateInfo:
    """GitHub Releases üzerinden en güncel kararlı sürümü kontrol eder."""
    api_url = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases?per_page=10"
    fn = fetcher or _fetch_json
    try:
        releases = fn(api_url, timeout)
    except HTTPError as exc:
        if exc.code == 404:
            return UpdateInfo(
                status="no_releases",
                current_version=APP_VERSION,
                latest_version=APP_VERSION,
                tag_name=f"v{APP_VERSION}",
                html_url=RELEASES_PAGE_URL,
                body="",
                published_at="",
                asset=None,
                checksum_asset=None,
                signature_asset=None,
                update_available=False,
                source_repository=f"{GITHUB_OWNER}/{GITHUB_REPO}",
                error_message="Henüz yayınlanmış GitHub Release bulunamadı.",
            )
        return UpdateInfo(
            status="offline",
            current_version=APP_VERSION,
            latest_version=APP_VERSION,
            tag_name=f"v{APP_VERSION}",
            html_url=RELEASES_PAGE_URL,
            body="",
            published_at="",
            asset=None,
            checksum_asset=None,
            signature_asset=None,
            update_available=False,
            source_repository=f"{GITHUB_OWNER}/{GITHUB_REPO}",
            error_message=f"GitHub API yanıt hatası: HTTP {exc.code}",
        )
    except (URLError, TimeoutError, OSError, http.client.HTTPException, json.JSONDecodeError) as exc:
        return UpdateInfo(
            status="offline",
            current_version=APP_VERSION,
            latest_version=APP_VERSION,
            tag_name=f"v{APP_VERSION}",
            html_url=RELEASES_PAGE_URL,
            body="",
            published_at="",
            asset=None,
            checksum_asset=None,
            signature_asset=None,
            update_available=False,
            source_repository=f"{GITHUB_OWNER}/{GITHUB_REPO}",
            error_message=f"Güncelleme sunucusuna ulaşılamadı ({exc}).",
        )

    if not isinstance(releases, list) or not releases:
        return UpdateInfo(
            status="no_releases",
            current_version=APP_VERSION,
            latest_version=APP_VERSION,
            tag_name=f"v{APP_VERSION}",
            html_url=RELEASES_PAGE_URL,
            body="",
            published_at="",
            asset=None,
            checksum_asset=None,
            signature_asset=None,
            update_available=False,
            source_repository=f"{GITHUB_OWNER}/{GITHUB_REPO}",
            error_message="Henüz yayınlanmış kararlı sürüm bulunamadı.",
        )

    try:
        latest = select_latest_release(releases)
    except UpdateError as exc:
        return UpdateInfo(
            status="no_releases",
            current_version=APP_VERSION,
            latest_version=APP_VERSION,
            tag_name=f"v{APP_VERSION}",
            html_url=RELEASES_PAGE_URL,
            body="",
            published_at="",
            asset=None,
            checksum_asset=None,
            signature_asset=None,
            update_available=False,
            source_repository=f"{GITHUB_OWNER}/{GITHUB_REPO}",
            error_message=str(exc),
        )

    tag_name = str(latest.get("tag_name") or f"v{APP_VERSION}")
    latest_ver = version_from_tag(tag_name)
    asset = extract_platform_asset(latest, latest_ver, platform=platform)
    checksum_asset = find_companion_asset(latest, asset, "checksum")
    sig_asset = find_companion_asset(latest, asset, "signature")
    update_avail = version_key(latest_ver) > version_key(APP_VERSION)

    return UpdateInfo(
        status="ok",
        current_version=APP_VERSION,
        latest_version=latest_ver,
        tag_name=tag_name,
        html_url=str(latest.get("html_url") or RELEASES_PAGE_URL),
        body=str(latest.get("body") or ""),
        published_at=str(latest.get("published_at") or ""),
        asset=asset,
        checksum_asset=checksum_asset,
        signature_asset=sig_asset,
        update_available=update_avail,
        source_repository=f"{GITHUB_OWNER}/{GITHUB_REPO}",
    )


def download_and_verify_update(
    info: UpdateInfo,
    dest_dir: Optional[Path] = None,
    byte_fetcher: Optional[Callable[[str, int], bytes]] = None,
) -> DownloadResult:
    """Platform paketini indirir; SHA-256 ve (yapılandırılmışsa) Ed25519 imzasını doğrular."""
    if not info.asset:
        raise UpdateError("Bu platform için uygun sürüm paketi bulunamadı.")
    if dest_dir is None:
        dest_dir = get_user_data_dir() / "updates" / info.latest_version
    dest_dir.mkdir(parents=True, exist_ok=True)

    fetch = byte_fetcher or _fetch_bytes
    safe_name = Path(info.asset.name).name
    target = dest_dir / safe_name
    part = dest_dir / f".{safe_name}.part"

    raw_pkg = fetch(_validate_download_url(info.asset.download_url), 60)
    try:
        part.write_bytes(raw_pkg)
        os.replace(part, target)
    finally:
        if part.exists():
            part.unlink()

    actual_sha = compute_sha256(target)
    sha_verified = False
    if info.checksum_asset:
        cs_text = fetch(_validate_download_url(info.checksum_asset.download_url), DEFAULT_TIMEOUT_SECONDS).decode("utf-8", errors="replace")
        expected_sha = parse_sha256_text(cs_text, asset_name=safe_name)
        if not expected_sha:
            raise UpdateError(f"Checksum dosyasında {safe_name} için SHA-256 değeri bulunamadı.")
        verify_sha256(target, expected_sha)
        sha_verified = True

    pubkey, sig_required = resolve_signature_policy()
    if info.signature_asset and pubkey:
        sig_bytes = fetch(_validate_download_url(info.signature_asset.download_url), DEFAULT_TIMEOUT_SECONDS)
        verify_ed25519_signature(target, sig_bytes, pubkey)
        sig_status = "verified"
    elif sig_required:
        raise UpdateError(
            "Güncelleme imzası (.sig) bulunamadı; public key tanımlı olduğu için imzasız paket güvenlik nedeniyle reddedildi."
        )
    else:
        sig_status = "unsigned_no_key" if not pubkey else "unsigned_allowed"

    msg_parts = [f"Paket indirildi: {target.name} (SHA-256: {'Doğrulandı' if sha_verified else actual_sha[:12]})"]
    if sig_status == "verified":
        msg_parts.append("Ed25519 dijital imza doğrulandı.")
    elif sig_status == "unsigned_no_key":
        msg_parts.append("Not: Ed25519 public key tanımlı olmadığından imza kontrolü atlandı (yalnızca SHA-256 doğrulandı).")

    return DownloadResult(
        file_path=str(target),
        file_name=target.name,
        size_bytes=target.stat().st_size,
        sha256=actual_sha,
        sha256_verified=sha_verified,
        signature_status=sig_status,
        can_self_update=is_frozen(),
        message=" ".join(msg_parts),
    )
