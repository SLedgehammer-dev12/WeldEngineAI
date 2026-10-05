"""
WPS Audit Router - Module 3
Runs independent compliance audits between candidate WPS and certified PQR.
Provides PDF certificate export and reference PQR document integrity check.
"""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from typing import Dict, Any, Optional
import json
import sqlite3
from backend.engines.audit_engine import perform_wps_audit
from backend.engines.pdf_engine import generate_audit_report_pdf, generate_pwps_pdf
from backend.database.db import get_db_connection, raise_db_http_error
from backend.documents import document_summary_for_pqr
from backend.storage import content_disposition

router = APIRouter(prefix="/api/audit", tags=["Audit"])

MAX_LIST_ITEMS = 500
MAX_STR_LEN = 5000


def _payload_too_large(data: Any, depth: int = 0) -> Optional[str]:
    """Rekürsif boyut kotası: PDF/audit uçlarında bellek/CPU DoS'u önler."""
    if depth > 6:
        return "Payload iç içe geçme derinliği çok fazla."
    if isinstance(data, str):
        return f"Metin alanı {MAX_STR_LEN} karakteri aşamaz." if len(data) > MAX_STR_LEN else None
    if isinstance(data, dict):
        for value in data.values():
            err = _payload_too_large(value, depth + 1)
            if err:
                return err
    elif isinstance(data, list):
        if len(data) > MAX_LIST_ITEMS:
            return f"Liste en fazla {MAX_LIST_ITEMS} öğe içerebilir."
        for value in data:
            err = _payload_too_large(value, depth + 1)
            if err:
                return err
    return None


def _payload_too_large(data: Any, depth: int = 0) -> Optional[str]:
    """Rekürsif boyut kotası: PDF/audit uçlarında bellek/CPU DoS'unu önler."""
    if depth > 6:
        return "Payload iç içe geçme derinliği çok fazla."
    if isinstance(data, str):
        return f"Metin alanı {MAX_STR_LEN} karakteri aşamaz." if len(data) > MAX_STR_LEN else None
    if isinstance(data, dict):
        for value in data.values():
            err = _payload_too_large(value, depth + 1)
            if err:
                return err
    elif isinstance(data, list):
        if len(data) > MAX_LIST_ITEMS:
            return f"Liste en fazla {MAX_LIST_ITEMS} öğe içerebilir."
        for value in data:
            err = _payload_too_large(value, depth + 1)
            if err:
                return err
    return None


def _attach_document_integrity(audit_res: Dict[str, Any], pqr_data: Dict[str, Any]) -> Dict[str, Any]:
    """Referans PQR'ın test sonuç raporu bütünlüğünü denetim sonucuna ekler."""
    conn = get_db_connection()
    try:
        pqr_row = None
        pqr_id = pqr_data.get("id")
        if pqr_id is not None:
            try:
                row = conn.execute("SELECT * FROM pqr_records WHERE id = ?", (int(pqr_id),)).fetchone()
                pqr_row = dict(row) if row else None
            except (TypeError, ValueError):
                pqr_row = None
        if pqr_row is None and pqr_data.get("pqr_number"):
            row = conn.execute(
                "SELECT * FROM pqr_records WHERE pqr_number = ?", (pqr_data["pqr_number"],)
            ).fetchone()
            pqr_row = dict(row) if row else None

        if pqr_row is None:
            audit_res["document_integrity"] = {
                "status": "BILINMIYOR",
                "status_label": "Arşiv Kaydı Bulunamadı (belge kontrolü yapılamadı)",
                "missing": [],
                "missing_labels": [],
                "doc_count": 0,
                "required_items": [],
            }
            return audit_res

        summary = document_summary_for_pqr(conn, pqr_row)
        summary["pqr_number"] = pqr_row.get("pqr_number")
        audit_res["document_integrity"] = summary

        if summary["status"] != "TAM":
            missing_txt = ", ".join(summary.get("missing_labels") or summary.get("missing") or []) or "Tüm raporlar"
            detail = (
                f"Referans PQR ({pqr_row.get('pqr_number')}) için zorunlu test sonuç raporları eksiktir: {missing_txt}. "
                "Denetim teknik olarak geçerli olsa da belge bütünlüğü tamamlanmadan imalat dosyası kapatılmamalıdır "
                "(ISO 3834-2 / şirket kalite sistemi)."
            )
            if summary["status"] == "EKSIK":
                detail = (
                    f"Referans PQR ({pqr_row.get('pqr_number')}) için hiç test sonuç raporu yüklenmemiştir. "
                    "Arşiv kaydı 'Rapor Eksik' olarak işaretlidir; denetim çıktısı belge teyidi olmadan sınırlı güvenilirliktedir."
                )
            audit_res.setdefault("audit_items", []).append({
                "parameter": "Referans PQR Belge Bütünlüğü (Test Sonuç Raporları)",
                "status": "WARNING",
                "rule": "ISO 3834-2 / Şirket Kalite Sistemi",
                "details": detail,
            })
            audit_res["total_checks"] = len(audit_res["audit_items"])
        return audit_res
    except (sqlite3.Error, ValueError, TypeError, KeyError):
        return audit_res
    finally:
        pass


def _payload_too_large(data: Any, depth: int = 0) -> Optional[str]:
    """Rekürsif boyut kotası: PDF/audit uçlarında bellek/CPU DoS'unu önler."""
    if depth > 6:
        return "Payload iç içe geçme derinliği çok fazla."
    if isinstance(data, str):
        return f"Metin alanı {MAX_STR_LEN} karakteri aşamaz." if len(data) > MAX_STR_LEN else None
    if isinstance(data, dict):
        for value in data.values():
            err = _payload_too_large(value, depth + 1)
            if err:
                return err
    elif isinstance(data, list):
        if len(data) > MAX_LIST_ITEMS:
            return f"Liste en fazla {MAX_LIST_ITEMS} öğe içerebilir."
        for value in data:
            err = _payload_too_large(value, depth + 1)
            if err:
                return err
    return None


class AuditRequest(BaseModel):
    audit_number: str = Field(..., max_length=200)
    wps_data: Dict[str, Any]
    pqr_data: Dict[str, Any]
    auditor_name: Optional[str] = Field(default="IWE Kaynak Koordinatörü", max_length=200)
    project_id: Optional[int] = None

    @field_validator("wps_data", "pqr_data")
    @classmethod
    def _validate_payload_size(cls, value):
        err = _payload_too_large(value)
        if err:
            raise ValueError(err)
        return value


@router.post("/run")
def run_audit(req: AuditRequest):
    """
    Executes deep essential variable compliance check.
    """
    audit_res = perform_wps_audit(req.pqr_data, req.wps_data)
    audit_res = _attach_document_integrity(audit_res, req.pqr_data)

    project_id = req.project_id if req.project_id is not None else req.pqr_data.get("project_id")

    # Save to audit_records table
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
        INSERT INTO audit_records (
            audit_number, wps_number, pqr_number, standard, application_method,
            status, overall_compliance, violations_data, qualified_ranges_data, auditor_name, project_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(audit_number) DO UPDATE SET
            status=excluded.status,
            overall_compliance=excluded.overall_compliance,
            violations_data=excluded.violations_data,
            qualified_ranges_data=excluded.qualified_ranges_data,
            project_id=COALESCE(excluded.project_id, audit_records.project_id)
        """, (
            req.audit_number, 
            req.wps_data.get("doc_number", "WPS-Candidate"),
            req.pqr_data.get("pqr_number", "PQR-Reference"),
            req.pqr_data.get("standard", "API 1104"),
            req.pqr_data.get("application_method", "manual"),
            audit_res["overall_status"],
            "COMPLIANT" if audit_res["is_compliant"] else "NON_COMPLIANT",
            json.dumps(audit_res["violations"]),
            json.dumps(audit_res["qualified_ranges"]),
            req.auditor_name,
            project_id,
        ))
        conn.commit()
    finally:
        conn.close()

    return audit_res


@router.post("/download-pdf")
def download_audit_pdf(req: AuditRequest):
    """
    Generates and returns the official Audit PDF certificate.
    """
    audit_res = perform_wps_audit(req.pqr_data, req.wps_data)
    audit_res = _attach_document_integrity(audit_res, req.pqr_data)
    pdf_bytes = generate_audit_report_pdf(audit_res, req.wps_data, req.pqr_data)
    
    filename = f"Audit_Report_{req.audit_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(filename)},
    )


@router.post("/download-pwps-pdf")
def download_pwps_pdf_endpoint(pwps_data: Dict[str, Any]):
    """
    Generates official pWPS document PDF.
    """
    err = _payload_too_large(pwps_data)
    if err:
        raise HTTPException(status_code=413, detail=err)
    pdf_bytes = generate_pwps_pdf(pwps_data)
    filename = f"{pwps_data.get('doc_number', 'pWPS')}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(filename)},
    )


@router.get("/list")
def list_audits(project_id: Optional[int] = None):
    conn = get_db_connection()
    try:
        sql = "SELECT * FROM audit_records WHERE 1=1"
        params = []
        if project_id is not None:
            sql += " AND project_id = ?"
            params.append(project_id)
        sql += " ORDER BY id DESC"
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        return rows
    finally:
        conn.close()
