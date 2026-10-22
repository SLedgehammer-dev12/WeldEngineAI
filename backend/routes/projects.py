"""
Projects Router - Proje Yönetim Modülü

Proje CRUD, ekip üyeleri, proje dokümanları (yükleme/indirme), proje bazlı
doküman numarası önerisi ve depolama yönetimi uçlarını sağlar.
"""

import sqlite3
import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from backend.validation import SizeLimitedModel

from backend.database.db import get_db_connection, raise_db_http_error
from backend.database.numbering import next_document_number
from backend.storage import (
    MAX_FILES_PER_PROJECT,
    MAX_FILE_SIZE_BYTES,
    StorageError,
    cleanup_orphans,
    content_disposition,
    disk_usage,
    move_to_trash,
    project_docs_dir,
    resolve_upload,
    save_bytes,
)

router = APIRouter(prefix="/api/projects", tags=["Projects"])

VALID_STATUS = {"ACTIVE", "ON_HOLD", "CLOSED"}


class ProjectCreate(SizeLimitedModel):
    project_code: str
    project_name: str
    client: Optional[str] = None
    contract_no: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    status: str = "ACTIVE"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    created_by: Optional[str] = "Kaynak Koordinatörü"


class ProjectUpdate(SizeLimitedModel):
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    client: Optional[str] = None
    contract_no: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class MemberCreate(SizeLimitedModel):
    name: str
    role: Optional[str] = None
    company: Optional[str] = None
    email: Optional[str] = None


class ProjectLayerSettings(SizeLimitedModel):
    bead_dia_factor: Optional[float] = None
    max_bead_width_mm: Optional[float] = None
    min_bead_width_mm: Optional[float] = None
    target_layer_thickness_mm: Optional[float] = None
    max_layer_thickness_mm: Optional[float] = None


def _project_counts(conn) -> Dict[int, Dict[str, int]]:
    counts: Dict[int, Dict[str, int]] = {}
    for table, key in [
        ("pwps_records", "pwps_count"),
        ("pqr_records", "pqr_count"),
        ("audit_records", "audit_count"),
    ]:
        try:
            rows = conn.execute(
                f"SELECT project_id, COUNT(*) FROM {table} WHERE project_id IS NOT NULL GROUP BY project_id"
            ).fetchall()
        except sqlite3.Error:
            rows = []
        for pid, n in rows:
            counts.setdefault(int(pid), {})[key] = int(n)
    return counts


def _get_project_or_404(conn, project_id: int) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Proje bulunamadı.")
    return dict(row)


def _pqr_doc_statuses(conn) -> Dict[int, Dict[str, Any]]:
    from backend.documents import load_active_doc_types, build_checklist

    doc_types = load_active_doc_types(conn)
    result: Dict[int, Dict[str, Any]] = {}
    rows = conn.execute(
        "SELECT id, standard, category, application_method, manufacturing_type FROM pqr_records"
    ).fetchall()
    for r in rows:
        d = dict(r)
        result[int(d["id"])] = build_checklist(d, doc_types.get(int(d["id"]), set()))
    return result


# ---------------------------------------------------------------------------
# Depolama uçları (/{project_id} rotasından ÖNCE tanımlanmalı)
# ---------------------------------------------------------------------------

@router.get("/storage/usage")
def get_storage_usage():
    return disk_usage()


@router.post("/storage/cleanup")
def cleanup_storage():
    conn = get_db_connection()
    try:
        result = cleanup_orphans(conn)
        return {"success": True, **result}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Proje CRUD
# ---------------------------------------------------------------------------

@router.get("")
def list_projects(status: Optional[str] = None, q: Optional[str] = None):
    conn = get_db_connection()
    try:
        sql = "SELECT * FROM projects WHERE 1=1"
        params: List[Any] = []
        if status:
            sql += " AND status = ?"
            params.append(status.upper())
        if q:
            sql += " AND (project_code LIKE ? OR project_name LIKE ? OR client LIKE ?)"
            like = f"%{q}%"
            params.extend([like, like, like])
        sql += " ORDER BY id DESC"
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

        counts = _project_counts(conn)

        # N+1 yerine proje başına tüm sayaçlar tek grup sorgusuyla toplanır.
        agg: Dict[int, Dict[str, int]] = {int(p["id"]): {} for p in rows}
        ids = list(agg.keys())
        if ids:
            placeholders = ",".join("?" * len(ids))
            for r in conn.execute(
                f"SELECT project_id, COUNT(*) c FROM project_members WHERE project_id IN ({placeholders}) GROUP BY project_id",
                ids,
            ).fetchall():
                agg[int(r["project_id"])]["member_count"] = int(r["c"])
            for r in conn.execute(
                f"SELECT project_id, COUNT(*) c FROM project_documents WHERE project_id IN ({placeholders}) GROUP BY project_id",
                ids,
            ).fetchall():
                agg[int(r["project_id"])]["document_count"] = int(r["c"])
            for r in conn.execute(
                f"""
                SELECT pr.project_id pid, COUNT(*) c FROM pqr_records pr
                WHERE pr.project_id IN ({placeholders})
                  AND pr.id NOT IN (SELECT DISTINCT pqr_id FROM pqr_documents WHERE COALESCE(is_deleted,0)=0)
                GROUP BY pr.project_id
                """,
                ids,
            ).fetchall():
                agg[int(r["pid"])]["missing_docs_count"] = int(r["c"])

        for p in rows:
            c = counts.get(int(p["id"]), {})
            a = agg.get(int(p["id"]), {})
            p["pwps_count"] = c.get("pwps_count", 0)
            p["pqr_count"] = c.get("pqr_count", 0)
            p["audit_count"] = c.get("audit_count", 0)
            p["missing_docs_count"] = a.get("missing_docs_count", 0)
            p["member_count"] = a.get("member_count", 0)
            p["document_count"] = a.get("document_count", 0)
        return rows
    finally:
        conn.close()


@router.post("")
def create_project(req: ProjectCreate):
    code = (req.project_code or "").strip().upper()
    if not code:
        raise HTTPException(status_code=400, detail="Proje kodu zorunludur.")
    status = (req.status or "ACTIVE").upper()
    if status not in VALID_STATUS:
        raise HTTPException(status_code=400, detail=f"Geçersiz proje durumu: {status}. Geçerli: {sorted(VALID_STATUS)}")
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO projects (
                project_code, project_name, client, contract_no, location, description,
                status, start_date, end_date, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code, req.project_name.strip(), req.client, req.contract_no, req.location,
                req.description, status, req.start_date, req.end_date, req.created_by,
            ),
        )
        conn.commit()
        return {"success": True, "id": cur.lastrowid, "project_code": code}
    except sqlite3.IntegrityError:
        conn.rollback()
        raise HTTPException(status_code=409, detail=f"'{code}' proje kodu zaten kayıtlı.")
    except (sqlite3.Error, ValueError, TypeError) as e:
        conn.rollback()
        raise_db_http_error(e, "Proje kaydı")
    finally:
        conn.close()


@router.get("/{project_id}")
def get_project(project_id: int):
    conn = get_db_connection()
    try:
        project = _get_project_or_404(conn, project_id)
        if project.get("layer_settings"):
            try:
                project["layer_settings"] = json.loads(project["layer_settings"])
            except (json.JSONDecodeError, TypeError):
                project["layer_settings"] = {}
        else:
            project["layer_settings"] = {}

        pwps_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, doc_number, standard, application_method, base_metal_1, welding_process, status, created_at "
                "FROM pwps_records WHERE project_id = ? ORDER BY id DESC",
                (project_id,),
            ).fetchall()
        ]
        pqr_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, pqr_number, pwps_id, standard, category, application_method, base_metal_1, "
                "welding_process, position, status, certified_by, certified_date, created_at "
                "FROM pqr_records WHERE project_id = ? ORDER BY id DESC",
                (project_id,),
            ).fetchall()
        ]
        doc_statuses = _pqr_doc_statuses(conn)
        for p in pqr_rows:
            summary = doc_statuses.get(int(p["id"]), {})
            p["doc_status"] = summary.get("status", "EKSIK")
            p["doc_count"] = summary.get("doc_count", 0)
            p["missing_docs"] = summary.get("missing", [])
            linked = conn.execute(
                "SELECT doc_number FROM pwps_records WHERE id = ?", (p.get("pwps_id"),)
            ).fetchone()
            p["pwps_number"] = linked[0] if linked else None

        audit_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, audit_number, wps_number, pqr_number, status, overall_compliance, created_at "
                "FROM audit_records WHERE project_id = ? ORDER BY id DESC",
                (project_id,),
            ).fetchall()
        ]
        members = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM project_members WHERE project_id = ? ORDER BY id", (project_id,)
            ).fetchall()
        ]
        documents = [
            dict(r)
            for r in conn.execute(
                "SELECT id, doc_no, title, revision, doc_type, issue_date, file_name, mime_type, "
                "size_bytes, sha256, uploaded_by, created_at FROM project_documents "
                "WHERE project_id = ? ORDER BY id DESC",
                (project_id,),
            ).fetchall()
        ]
        missing_count = sum(1 for p in pqr_rows if p["doc_status"] != "TAM")
        return {
            **project,
            "pwps_records": pwps_rows,
            "pqr_records": pqr_rows,
            "audit_records": audit_rows,
            "members": members,
            "documents": documents,
            "stats": {
                "pwps_count": len(pwps_rows),
                "pqr_count": len(pqr_rows),
                "audit_count": len(audit_rows),
                "member_count": len(members),
                "document_count": len(documents),
                "pqr_missing_docs_count": missing_count,
            },
        }
    finally:
        conn.close()


@router.patch("/{project_id}")
def update_project(project_id: int, req: ProjectUpdate):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        updates: Dict[str, Any] = {}
        for field in ("project_code", "project_name", "client", "contract_no", "location",
                      "description", "status", "start_date", "end_date"):
            value = getattr(req, field)
            if value is not None:
                updates[field] = value
        if "project_code" in updates:
            updates["project_code"] = updates["project_code"].strip().upper()
            if not updates["project_code"]:
                raise HTTPException(status_code=400, detail="Proje kodu boş olamaz.")
        if "status" in updates:
            updates["status"] = updates["status"].upper()
            if updates["status"] not in VALID_STATUS:
                raise HTTPException(status_code=400, detail=f"Geçersiz proje durumu: {updates['status']}")
        if not updates:
            return {"success": True, "message": "Güncellenecek alan yok."}
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        try:
            conn.execute(
                f"UPDATE projects SET {set_clause} WHERE id = ?",
                (*updates.values(), project_id),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            raise HTTPException(status_code=409, detail="Proje kodu başka bir projede kayıtlı.")
        return {"success": True, "id": project_id, "updated": list(updates.keys())}
    finally:
        conn.close()


@router.put("/{project_id}/layer-settings")
def set_project_layer_settings(project_id: int, req: ProjectLayerSettings):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        data = {k: v for k, v in req.model_dump().items() if v is not None}
        try:
            conn.execute(
                "UPDATE projects SET layer_settings = ? WHERE id = ?",
                (json.dumps(data) if data else None, project_id),
            )
            conn.commit()
        except sqlite3.Error as e:
            conn.rollback()
            raise_db_http_error(e, "Proje katman ayarları")
        return {"success": True, "layer_settings": data}
    finally:
        conn.close()


@router.delete("/{project_id}")
def delete_project(project_id: int):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        counts = {}
        for table in ("pwps_records", "pqr_records", "audit_records"):
            counts[table] = conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE project_id = ?", (project_id,)
            ).fetchone()[0]
        linked = sum(counts.values())
        if linked:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Proje silinemez: bağlı kayıtlar mevcut "
                    f"(pWPS: {counts['pwps_records']}, PQR: {counts['pqr_records']}, Denetim: {counts['audit_records']}). "
                    "Önce kayıtları başka projeye taşıyın veya projeyi CLOSED durumuna alın."
                ),
            )
        docs = conn.execute(
            "SELECT file_path FROM project_documents WHERE project_id = ?", (project_id,)
        ).fetchall()
        for (rel_path,) in docs:
            if rel_path:
                move_to_trash(rel_path)
        conn.execute("DELETE FROM project_documents WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM project_members WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        conn.commit()
        return {"success": True, "message": "Proje silindi."}
    finally:
        conn.close()


@router.get("/{project_id}/next-number")
def get_next_number(project_id: int, kind: str = "pqr"):
    conn = get_db_connection()
    try:
        project = _get_project_or_404(conn, project_id)
        number = next_document_number(conn, kind, project_code=project["project_code"])
        return {"kind": kind, "suggested_number": number}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Ekip üyeleri
# ---------------------------------------------------------------------------

@router.get("/{project_id}/members")
def list_members(project_id: int):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM project_members WHERE project_id = ? ORDER BY id", (project_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.post("/{project_id}/members")
def add_member(project_id: int, req: MemberCreate):
    if not (req.name or "").strip():
        raise HTTPException(status_code=400, detail="Üye adı zorunludur.")
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO project_members (project_id, name, role, company, email) VALUES (?, ?, ?, ?, ?)",
            (project_id, req.name.strip(), req.role, req.company, req.email),
        )
        conn.commit()
        return {"success": True, "id": cur.lastrowid}
    finally:
        conn.close()


@router.delete("/{project_id}/members/{member_id}")
def delete_member(project_id: int, member_id: int):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        cur = conn.execute(
            "DELETE FROM project_members WHERE id = ? AND project_id = ?", (member_id, project_id)
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Üye bulunamadı.")
        return {"success": True}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Proje dokümanları
# ---------------------------------------------------------------------------

@router.get("/{project_id}/documents")
def list_project_documents(project_id: int):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        rows = conn.execute(
            "SELECT id, project_id, doc_no, title, revision, doc_type, issue_date, file_name, "
            "mime_type, size_bytes, sha256, uploaded_by, created_at FROM project_documents "
            "WHERE project_id = ? ORDER BY id DESC",
            (project_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.post("/{project_id}/documents")
async def upload_project_document(
    project_id: int,
    file: UploadFile = File(...),
    title: str = Form(...),
    doc_no: Optional[str] = Form(None),
    revision: Optional[str] = Form(None),
    doc_type: Optional[str] = Form(None),
    issue_date: Optional[str] = Form(None),
    uploaded_by: Optional[str] = Form(None),
):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        count = conn.execute(
            "SELECT COUNT(*) FROM project_documents WHERE project_id = ?", (project_id,)
        ).fetchone()[0]
        if count >= MAX_FILES_PER_PROJECT:
            raise HTTPException(status_code=400, detail=f"Proje başına en fazla {MAX_FILES_PER_PROJECT} doküman yüklenebilir.")
        # Sınırlı oku: Content-Length atlatılsa (chunked) bile bellekte en fazla MAX+1 tutulur.
        content = await file.read(MAX_FILE_SIZE_BYTES + 1)
        if len(content) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Dosya boyutu {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB sınırını aşıyor.",
            )
        try:
            meta = save_bytes(content, file.filename or "belge", project_docs_dir(project_id))
        except StorageError as e:
            raise HTTPException(status_code=400, detail=str(e))
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO project_documents (
                project_id, doc_no, title, revision, doc_type, issue_date,
                file_name, stored_name, file_path, mime_type, size_bytes, sha256, uploaded_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id, doc_no, title.strip(), revision, doc_type, issue_date,
                meta["file_name"], meta["stored_name"], meta["file_path"], meta["mime_type"],
                meta["size_bytes"], meta["sha256"], uploaded_by,
            ),
        )
        conn.commit()
        return {"success": True, "id": cur.lastrowid, **{k: meta[k] for k in ("file_name", "size_bytes", "sha256")}}
    finally:
        conn.close()


@router.get("/{project_id}/documents/{document_id}/download")
def download_project_document(project_id: int, document_id: int, inline: bool = False):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        row = conn.execute(
            "SELECT * FROM project_documents WHERE id = ? AND project_id = ?",
            (document_id, project_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Doküman bulunamadı.")
        doc = dict(row)
        try:
            path = resolve_upload(doc["file_path"])
        except StorageError:
            raise HTTPException(status_code=404, detail="Dosya yolu geçersiz.")
        if not path.exists():
            raise HTTPException(status_code=404, detail="Dosya diskte bulunamadı.")
        disposition = "inline" if inline else "attachment"
        headers = {"Content-Disposition": content_disposition(doc.get("file_name", "belge"), disposition), "Cache-Control": "no-store"}
        _mime = (doc.get("mime_type") or "").split(";")[0].strip().lower()
        if inline and _mime != "application/pdf":
            headers["Content-Security-Policy"] = "sandbox"
        return FileResponse(
            str(path),
            media_type=doc.get("mime_type") or "application/octet-stream",
            headers=headers,
        )
    finally:
        conn.close()


@router.delete("/{project_id}/documents/{document_id}")
def delete_project_document(project_id: int, document_id: int):
    conn = get_db_connection()
    try:
        _get_project_or_404(conn, project_id)
        row = conn.execute(
            "SELECT file_path FROM project_documents WHERE id = ? AND project_id = ?",
            (document_id, project_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Doküman bulunamadı.")
        if row["file_path"]:
            move_to_trash(row["file_path"])
        conn.execute("DELETE FROM project_documents WHERE id = ?", (document_id,))
        conn.commit()
        return {"success": True, "message": "Doküman silindi."}
    finally:
        conn.close()
