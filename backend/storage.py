"""
Belge depolama katmanı (PQR test raporları, proje dokümanları).

- Dosyalar static/ dışında WPS_UPLOAD_DIR altında saklanır (varsayılan: <repo>/uploads).
- Fiziksel dosya adı UUID tabanlıdır; orijinal ad DB'de tutulur.
- Soft-delete: dosya trash/ altına taşınır, künye ve gerekçe DB'de kalır.
- Path traversal korumalı çözümleme; SHA-256 bütünlük özeti kaydedilir.
"""

import hashlib
import os
import re
import shutil
import uuid
import sqlite3
from pathlib import Path
from typing import Dict, Optional, Set
from urllib.parse import quote
from backend.version import get_user_data_dir, is_frozen

BASE_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_UPLOAD_DIR = (get_user_data_dir() / "uploads") if is_frozen() else (BASE_DIR / "uploads")
UPLOAD_ROOT = Path(os.environ.get("WPS_UPLOAD_DIR", str(_DEFAULT_UPLOAD_DIR))).resolve()

ALLOWED_EXTENSIONS = {
    ".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff",
    ".doc", ".docx", ".xls", ".xlsx", ".txt", ".csv",
}

EXTENSION_MIME_MAP = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
    ".csv": "text/csv",
}

MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_FILES_PER_PQR = 20
MAX_FILES_PER_PROJECT = 50

# Uzantı → izin verilen dosya imzası (magic bytes). Metin türleri (.txt/.csv) atlanır.
_MAGIC_SIGNATURES = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".tif": (b"II*\x00", b"MM\x00*"),
    ".tiff": (b"II*\x00", b"MM\x00*"),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", b"{\\rtf"),
    ".xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".docx": (b"PK\x03\x04",),
    ".xlsx": (b"PK\x03\x04",),
}


class StorageError(ValueError):
    pass


def ensure_upload_root() -> Path:
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    return UPLOAD_ROOT


def sanitize_filename(name: str) -> str:
    base = os.path.basename(name or "").strip() or "belge"
    base = re.sub(r"[^\w\s.\-()]", "_", base, flags=re.UNICODE)
    base = re.sub(r"\s+", " ", base).strip()
    return base[:180] or "belge"


def content_disposition(filename: str, disposition: str = "attachment") -> str:
    """Güvenli Content-Disposition başlığı üretir (CRLF/quote injection koruması).

    `filename*` RFC 5987/6266 kodlamasıyla UTF-8 adı da taşır.
    """
    safe = sanitize_filename(filename or "belge").replace('"', "_")
    return f"{disposition}; filename=\"{safe}\"; filename*=UTF-8''{quote(safe)}"


def validate_upload(filename: str, size_bytes: int) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise StorageError(
            f"Desteklenmeyen dosya türü: '{ext or 'uzantısız'}'. İzinli türler: "
            + ", ".join(sorted(ALLOWED_EXTENSIONS))
        )
    if size_bytes <= 0:
        raise StorageError("Boş dosya yüklenemez.")
    if size_bytes > MAX_FILE_SIZE_BYTES:
        raise StorageError(
            f"Dosya boyutu {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB sınırını aşıyor "
            f"({size_bytes / (1024 * 1024):.1f} MB)."
        )
    return ext


def pqr_docs_dir(pqr_id: int) -> Path:
    return ensure_upload_root() / "pqr" / str(int(pqr_id))


def project_docs_dir(project_id: int) -> Path:
    return ensure_upload_root() / "projects" / str(int(project_id))


def _signature_matches(ext: str, content: bytes) -> bool:
    """Uzantı-imza uyumunu kontrol eder. PDF imzası ilk 1024 baytta aranır (BOM/önek toleransı)."""
    signatures = _MAGIC_SIGNATURES.get(ext)
    if not signatures:
        return True
    if ext == ".pdf":
        return b"%PDF" in content[:1024]
    return any(content.startswith(sig) for sig in signatures)


def save_bytes(content: bytes, original_name: str, target_dir: Path) -> Dict[str, object]:
    """Dosyayı UUID adıyla diske yazar; künye sözlüğü döner."""
    original_name = sanitize_filename(original_name)
    ext = validate_upload(original_name, len(content))
    if not _signature_matches(ext, content):
        raise StorageError(
            f"Dosya içeriği uzantısıyla uyuşmuyor ({ext}). Lütfen geçerli bir dosya yükleyin."
        )
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = target_dir / stored_name
    dest.write_bytes(content)
    rel_path = str(dest.relative_to(UPLOAD_ROOT))
    return {
        "file_name": original_name,
        "stored_name": stored_name,
        "file_path": rel_path,
        "mime_type": EXTENSION_MIME_MAP.get(ext, "application/octet-stream"),
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


def resolve_upload(rel_path: str) -> Path:
    """Kayıtlı göreli yolu güvenli şekilde mutlak yola çevirir (path traversal koruması).

    NOT: Eski `str(candidate).startswith(str(UPLOAD_ROOT))` kontrolü, `../uploads_evil`
    gibi kardeş dizinleri yanlışlıkla geçiriyordu; `relative_to` kesin sınır kontrolü yapar.
    """
    candidate = (UPLOAD_ROOT / (rel_path or "")).resolve()
    try:
        candidate.relative_to(UPLOAD_ROOT)
    except ValueError:
        raise StorageError("Geçersiz dosya yolu.")
    return candidate


def move_to_trash(rel_path: str) -> Optional[str]:
    """Soft-delete edilen dosyayı trash/ altına taşır; yeni göreli yolu döner."""
    try:
        src = resolve_upload(rel_path)
    except StorageError:
        return None
    if not src.exists():
        return None
    trash = ensure_upload_root() / "trash"
    trash.mkdir(parents=True, exist_ok=True)
    dest = trash / f"{uuid.uuid4().hex}_{src.name}"
    shutil.move(str(src), str(dest))
    return str(dest.relative_to(UPLOAD_ROOT))


def disk_usage() -> Dict[str, object]:
    ensure_upload_root()
    total = 0
    file_count = 0
    for p in UPLOAD_ROOT.rglob("*"):
        if p.is_file():
            total += p.stat().st_size
            file_count += 1
    return {
        "upload_root": str(UPLOAD_ROOT),
        "file_count": file_count,
        "total_bytes": total,
        "total_mb": round(total / (1024 * 1024), 2),
        "max_file_size_mb": MAX_FILE_SIZE_BYTES // (1024 * 1024),
    }


def cleanup_orphans(conn) -> Dict[str, int]:
    """DB'de referansı kalmayan (veya soft-delete edilmiş) dosyaları trash'e taşır."""
    ensure_upload_root()
    referenced: Set[str] = set()
    for table, col in [("pqr_documents", "file_path"), ("project_documents", "file_path")]:
        try:
            cur = conn.execute(f"SELECT {col} FROM {table} WHERE {col} IS NOT NULL AND COALESCE(is_deleted, 0) = 0")
            referenced.update(r[0] for r in cur.fetchall() if r[0])
        except (sqlite3.Error, ValueError):
            pass
    moved = 0
    scanned = 0
    for p in UPLOAD_ROOT.rglob("*"):
        if not p.is_file():
            continue
        if "trash" in p.parts:
            continue
        scanned += 1
        rel = str(p.relative_to(UPLOAD_ROOT))
        if rel not in referenced:
            move_to_trash(rel)
            moved += 1
    return {"scanned": scanned, "moved_to_trash": moved}
