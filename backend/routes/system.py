"""System Router - Sürüm bilgisi ve güvenli güncelleme kontrol/indirme uç noktaları."""

from dataclasses import asdict
from typing import Optional
from fastapi import APIRouter, HTTPException
from backend.services.updater import (
    UpdateError,
    check_for_updates,
    download_and_verify_update,
    resolve_signature_policy,
)
from backend.validation import SizeLimitedModel
from backend.version import APP_NAME, APP_VERSION, RELEASES_PAGE_URL, is_frozen

router = APIRouter(prefix="/api/system", tags=["System"])


class UpdateDownloadRequest(SizeLimitedModel):
    expected_version: Optional[str] = None


@router.get("/version")
def system_version():
    """Uygulama adını, sürümünü ve güncelleme imza politikasını döndürür."""
    _, sig_enforced = resolve_signature_policy()
    return {
        "app_name": APP_NAME,
        "version": APP_VERSION,
        "frozen": is_frozen(),
        "can_self_update": is_frozen(),
        "releases_url": RELEASES_PAGE_URL,
        "signature_enforced": sig_enforced,
    }


@router.get("/update-check")
def system_update_check():
    """GitHub Releases üzerinden en güncel kararlı sürümü kontrol eder."""
    info = check_for_updates()
    _, sig_enforced = resolve_signature_policy()
    return {
        "status": info.status,
        "current_version": info.current_version,
        "latest_version": info.latest_version,
        "tag_name": info.tag_name,
        "html_url": info.html_url,
        "release_notes": info.body,
        "published_at": info.published_at,
        "update_available": info.update_available,
        "asset": asdict(info.asset) if info.asset else None,
        "checksum_available": info.checksum_asset is not None,
        "signature_available": info.signature_asset is not None,
        "can_self_update": is_frozen(),
        "signature_enforced": sig_enforced,
        "error_message": info.error_message,
    }


@router.post("/update-download")
def system_update_download(req: Optional[UpdateDownloadRequest] = None):
    """Son sürüm paketini indirir; SHA-256 ve (yapılandırılmışsa) Ed25519 imzasını doğrular."""
    info = check_for_updates()
    if info.status != "ok":
        raise HTTPException(status_code=503, detail=info.error_message or "Güncelleme bilgisi alınamadı.")
    if req and req.expected_version and req.expected_version.lstrip("v") != info.latest_version.lstrip("v"):
        raise HTTPException(
            status_code=409,
            detail=f"Sürüm uyuşmazlığı: beklenen {req.expected_version}, bulunan {info.latest_version}.",
        )
    try:
        res = download_and_verify_update(info)
        return asdict(res)
    except UpdateError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
