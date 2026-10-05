"""
PQR test sonuç raporu (kanıt belgesi) kontrol listesi ve belge bütünlüğü durumu.

Belge türü kodları DB'de saklanır; etiketler UI ve PDF çıktısı için kullanılır.
Kontrol listesi standart + kategori + uygulama yöntemine göre zorunlu belgeleri belirler:
- API 1104: tensile + bend (zorunlu); Category II/Annex A -> CVN; Annex A -> CTOD;
  Annex B -> sertlik (HV); mekanize/otomatik -> NDT.
- ASME Section IX: tensile + bend (zorunlu); tokluk kategorisi -> CVN;
  mekanize/otomatik -> NDT.
"""

import sqlite3
from typing import Any, Dict, List, Optional, Set

DOC_TYPES: Dict[str, str] = {
    "tensile": "Çekme Testi Raporu (Tensile)",
    "bend": "Eğme Testi Raporu (Guided Bend)",
    "nick_break": "Nick-Break Test Raporu",
    "charpy": "Charpy V-Notch (CVN) Raporu",
    "ctod": "CTOD / Kırılma Mekaniği Raporu",
    "hardness": "Sertlik (HV10) Ölçüm Raporu",
    "ndt": "NDT Raporu (RT / UT / MT / PT)",
    "heat_input": "Isı Girdisi / Kaynak Parametre Kaydı",
    "lab": "Laboratuvar / MTC Belgesi",
    "other": "Diğer",
}

DOC_STATUS_LABELS = {
    "TAM": "Tam (Tüm Zorunlu Raporlar Mevcut)",
    "KISMI": "Kısmi (Bazı Raporlar Eksik)",
    "EKSIK": "Rapor Eksik",
}

_AUTOMATION = {"mechanized", "automatic", "mekanize", "otomatik"}


def _is_toughness_category(category: str) -> bool:
    cat = (category or "").lower()
    return any(k in cat for k in ["category ii", "toughness", "tokluk", "kategori ii"])


def required_doc_codes(
    standard: str,
    category: str,
    application_method: str,
    standard_route: Optional[str] = None,
    manufacturing_type: Optional[str] = None,
) -> List[str]:
    std = (standard or "API 1104").lower()
    cat = (category or "").lower()
    route = (standard_route or "").lower()
    mfg = (manufacturing_type or "").lower()
    app = (application_method or "manual").lower()

    required = ["tensile", "bend"]

    if std.startswith("api"):
        is_annex_a = "annex a" in cat or "annex_a" in route
        is_annex_b = "annex b" in cat or "annex_b" in route or "hot" in mfg or "canlı" in mfg or "canli" in mfg
        if _is_toughness_category(category) or is_annex_a or is_annex_b:
            required.append("charpy")
        if is_annex_a:
            required.append("ctod")
        if is_annex_b:
            required.append("hardness")
    else:
        if _is_toughness_category(category):
            required.append("charpy")

    if app in _AUTOMATION:
        required.append("ndt")

    # Sıra koru, tekrarları kaldır
    seen: Set[str] = set()
    return [c for c in required if not (c in seen or seen.add(c))]


def build_checklist(
    pqr_row: Dict[str, Any],
    provided_types: Set[str],
) -> Dict[str, Any]:
    required = required_doc_codes(
        standard=pqr_row.get("standard", "API 1104"),
        category=pqr_row.get("category", "Category I"),
        application_method=pqr_row.get("application_method", "manual"),
        standard_route=pqr_row.get("standard_route"),
        manufacturing_type=pqr_row.get("manufacturing_type"),
    )
    provided = set(provided_types or set())
    items = [
        {
            "code": code,
            "label": DOC_TYPES.get(code, code),
            "required": True,
            "provided": code in provided,
        }
        for code in required
    ]
    extras = [
        {"code": code, "label": DOC_TYPES.get(code, code), "required": False, "provided": True}
        for code in sorted(provided - set(required))
        if code in DOC_TYPES
    ]
    missing = [i for i in items if not i["provided"]]
    if not provided:
        status = "EKSIK"
    elif missing:
        status = "KISMI"
    else:
        status = "TAM"
    return {
        "status": status,
        "status_label": DOC_STATUS_LABELS.get(status, status),
        "required_items": items,
        "extra_items": extras,
        "missing": [i["code"] for i in missing],
        "missing_labels": [i["label"] for i in missing],
        "provided_types": sorted(provided),
    }


def load_active_doc_types(conn) -> Dict[int, Set[str]]:
    """Tüm PQR'lar için aktif (silinmemiş) belge türlerini tek sorguda toplar."""
    result: Dict[int, Set[str]] = {}
    try:
        rows = conn.execute(
            "SELECT pqr_id, doc_type FROM pqr_documents WHERE COALESCE(is_deleted, 0) = 0"
        ).fetchall()
    except (sqlite3.Error, ValueError):
        return result
    for pqr_id, doc_type in rows:
        result.setdefault(int(pqr_id), set()).add(doc_type)
    return result


def document_summary_for_pqr(conn, pqr_row: Dict[str, Any]) -> Dict[str, Any]:
    provided: Set[str] = set()
    if pqr_row.get("id") is not None:
        try:
            rows = conn.execute(
                "SELECT doc_type FROM pqr_documents WHERE pqr_id = ? AND COALESCE(is_deleted, 0) = 0",
                (int(pqr_row["id"]),),
            ).fetchall()
            provided = {r[0] for r in rows}
        except (sqlite3.Error, ValueError):
            provided = set()
    checklist = build_checklist(pqr_row, provided)
    try:
        count_row = conn.execute(
            "SELECT COUNT(*) FROM pqr_documents WHERE pqr_id = ? AND COALESCE(is_deleted, 0) = 0",
            (int(pqr_row["id"]),),
        ).fetchone()
        doc_count = int(count_row[0]) if count_row else 0
    except (sqlite3.Error, ValueError):
        doc_count = 0
    checklist["doc_count"] = doc_count
    return checklist
