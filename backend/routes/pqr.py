"""
PQR Router - Module 2
Handles PQR destructive test lists, 2D/3D cutting layouts, test result evaluation,
and registered PQR database archiving (proje bazlı tescil + kanıt belgeleri).
"""

from fastapi import APIRouter, Body, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from typing import List, Optional, Dict, Any
import io
import json
import logging
import sqlite3
from datetime import datetime

from backend.validation import SizeLimitedModel
from backend.engines.pqr import (
    SpecimenPlanRequest,
    SavePQRRequest,
    RegisterPQRRequest,
    EvaluateTestRequest,
    compute_fit_check,
    KERF_MM,
    MIN_GAP_MM,
    evaluate_tensile_logic,
    evaluate_pqr_test_result_logic,
    collect_test_failures,
    compute_specimen_plan_logic,
    PQR_EXPORT_COLUMNS,
    generate_pqr_xlsx_bytes,
    generate_pqr_csv_bytes,
)
from backend.engines.api1104_engine import (
    get_api1104_qualified_thickness_range, 
    get_api1104_qualified_diameter_range
)
from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.iso15614_engine import (
    get_iso15614_test_specimens_and_range,
    evaluate_iso15608_group
)
from backend.engines.pdf_engine import (
    generate_asme_qw483_pqr_pdf,
    generate_api1104_pqr_pdf,
    generate_pqr_pdf
)
from backend.database.db import get_db_connection, raise_db_http_error
from backend.database.numbering import next_document_number
from backend.database.seed_data import API5L_MATERIALS, ASME_MATERIALS
from backend.documents import (
    DOC_TYPES,
    build_checklist,
    document_summary_for_pqr,
    load_active_doc_types,
)
from backend.storage import (
    MAX_FILES_PER_PQR,
    MAX_FILE_SIZE_BYTES,
    StorageError,
    content_disposition,
    move_to_trash,
    pqr_docs_dir,
    resolve_upload,
    save_bytes,
)
from backend.routes.pwps import SavePWPSRequest, _build_layer_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pqr", tags=["PQR"])

# Backward-compatibility alias for internal callers / test suites
_collect_test_failures = collect_test_failures


def _get_pqr_row_or_404(conn: sqlite3.Connection, pqr_id: int) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM pqr_records WHERE id = ?", (pqr_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="PQR kaydı bulunamadı.")
    return dict(row)


def _parse_pqr_json_columns(d: Dict[str, Any]) -> Dict[str, Any]:
    """Parse TEXT JSON columns into dicts and derive filler class/group."""
    for json_col in ("qualified_range_data", "filler_metal_data", "test_results_data"):
        if isinstance(d.get(json_col), str) and d[json_col]:
            try:
                d[json_col] = json.loads(d[json_col])
            except (json.JSONDecodeError, TypeError):
                pass
    if isinstance(d.get("filler_metal_data"), dict):
        fm = d["filler_metal_data"]
        d["filler_group"] = fm.get("group", fm.get("api_group", 1))
        d["filler_metal_class"] = fm.get("class", fm.get("classification", "E6010"))
    return d


def _upsert_pwps_record(cursor: sqlite3.Cursor, req: SavePWPSRequest, project_id: Optional[int]) -> Optional[int]:
    cursor.execute("""
    INSERT INTO pwps_records (
        doc_number, standard, manufacturing_type, application_method, category,
        pipe_nps, pipe_od_mm, pipe_od_in, wall_thickness_mm, wall_thickness_in,
        base_metal_1, base_metal_2, joint_type, bevel_angle, root_face_mm, root_gap_mm,
        welding_process, position, progression, passes_data, author, project_id, status,
        layer_settings
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'REGISTERED', ?)
    ON CONFLICT(doc_number) DO UPDATE SET
        standard=excluded.standard,
        manufacturing_type=excluded.manufacturing_type,
        application_method=excluded.application_method,
        category=excluded.category,
        pipe_nps=excluded.pipe_nps,
        pipe_od_mm=excluded.pipe_od_mm,
        pipe_od_in=excluded.pipe_od_in,
        wall_thickness_mm=excluded.wall_thickness_mm,
        wall_thickness_in=excluded.wall_thickness_in,
        base_metal_1=excluded.base_metal_1,
        base_metal_2=excluded.base_metal_2,
        joint_type=excluded.joint_type,
        bevel_angle=excluded.bevel_angle,
        root_face_mm=excluded.root_face_mm,
        root_gap_mm=excluded.root_gap_mm,
        welding_process=excluded.welding_process,
        position=excluded.position,
        progression=excluded.progression,
        passes_data=excluded.passes_data,
        author=excluded.author,
        project_id=excluded.project_id,
        status='REGISTERED',
        layer_settings=excluded.layer_settings
    """, (
        req.doc_number, req.standard, req.manufacturing_type, req.application_method, req.category,
        req.pipe_nps, req.pipe_od_mm, req.pipe_od_in, req.wall_thickness_mm, req.wall_thickness_in,
        req.base_metal_1, req.base_metal_2, req.joint_type, req.bevel_angle, req.root_face_mm, req.root_gap_mm,
        req.welding_process, req.position, req.progression,
        json.dumps([p.model_dump() for p in req.passes]), req.author, project_id,
        _build_layer_settings(req)
    ))
    row = cursor.execute("SELECT id FROM pwps_records WHERE doc_number = ?", (req.doc_number,)).fetchone()
    return int(row[0]) if row else None


@router.post("/specimen-plan")
def get_specimen_plan(req: SpecimenPlanRequest):
    """
    Computes required destructive test specimens and 3D clock quadrant coordinates.
    """
    try:
        return compute_specimen_plan_logic(req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/evaluate-tensile")
def evaluate_tensile(
    smts_mpa: float,
    observed_strength_mpa: float,
    break_location: str
):
    """
    API 1104 Section 5.6.2.3 Acceptance Criteria for Tensile Strength.
    """
    return evaluate_tensile_logic(smts_mpa, observed_strength_mpa, break_location)


@router.post("/evaluate-test")
def evaluate_test(req: EvaluateTestRequest):
    """
    Evaluates a single PQR destructive test against API 1104 / ASME Section IX limits.
    Covers Tensile (§5.6.2), Nick-Break (§5.6.3), Guided-Bend (§5.6.4), Charpy CVN, and Hardness tests.
    """
    measured_val = req.measured_val if req.measured_val is not None else (
        req.value if req.value is not None else (
            req.flaw_size_mm if req.flaw_size_mm is not None else 0.0
        )
    )
    try:
        return evaluate_pqr_test_result_logic(
            test_type=req.test_type,
            measured_val=measured_val,
            base_metal=req.base_metal or "X52",
            break_location=req.break_location or "weld",
            specimen_thickness_mm=req.specimen_thickness_mm,
            smys_min=req.smys_min,
            standard=req.standard or "API 1104"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/save")
def save_pqr(req: SavePQRRequest):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Compute qualified range snapshot
        if req.standard.startswith("API"):
            t_rng = get_api1104_qualified_thickness_range(
                tested_t_mm=req.wall_thickness_mm, 
                category=req.category,
                application_method=req.application_method,
                standard_route=req.standard_route or "section_5"
            )
            d_rng = get_api1104_qualified_diameter_range(
                tested_d_mm=req.pipe_od_mm,
                application_method=req.application_method,
                standard_route=req.standard_route or "section_5"
            )
            range_snapshot = {
                "thickness": t_rng["display_range"],
                "diameter": d_rng["display_range"],
                "base_metal": f"Nominal SMYS <= {req.base_metal_1}",
                "filler_metal": req.filler_metal_class,
                "position": "Fixed (5G) qualifies Roll (1G); diameter is non-essential in Section 5" if "5G" in req.position else req.position
            }
        elif "ISO" in req.standard or "15614" in req.standard:
            grp = evaluate_iso15608_group(req.base_metal_1)["iso15608_group"]
            iso_rng = get_iso15614_test_specimens_and_range(
                coupon_thickness_t_mm=req.wall_thickness_mm,
                pipe_od_mm=req.pipe_od_mm,
                level=2,
                material_group=grp,
                pwht_applied=req.pwht_applied
            )
            range_snapshot = {
                "thickness": iso_rng["qualified_thickness_range"]["display"],
                "diameter": iso_rng["qualified_diameter_range"]["display"],
                "base_metal": f"ISO/TR 15608 Group {grp}",
                "filler_metal": req.filler_metal_class,
                "position": "All Positions (PA, PC, PE, PF)" if ("5G" in req.position or "PF" in req.position) else req.position
            }
        else:
            asme_rng = get_asme_test_specimens_and_range(req.wall_thickness_mm)
            range_snapshot = {
                "thickness": asme_rng["qualified_thickness_range"]["display"],
                "diameter": "All Diameters",
                "base_metal": req.base_metal_1,
                "position": "All Positions"
            }

        cursor.execute("""
        INSERT INTO pqr_records (
            pqr_number, pwps_id, project_id, standard, manufacturing_type, application_method, category,
            pipe_od_mm, wall_thickness_mm, base_metal_1, base_metal_2,
            welding_process, position, progression, filler_metal_data,
            heat_input_min, heat_input_max, max_interpass_c, min_preheat_c,
            pwht_applied, pwht_notes, test_results_data, qualified_range_data,
            backgouged_root, backing_used, joint_type, hot_tap_fitting, hot_tap_view,
            certified_by, certified_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(pqr_number) DO UPDATE SET
            standard=excluded.standard,
            pipe_od_mm=excluded.pipe_od_mm,
            wall_thickness_mm=excluded.wall_thickness_mm,
            test_results_data=excluded.test_results_data,
            qualified_range_data=excluded.qualified_range_data,
            backgouged_root=excluded.backgouged_root,
            backing_used=excluded.backing_used,
            joint_type=excluded.joint_type,
            hot_tap_fitting=excluded.hot_tap_fitting,
            hot_tap_view=excluded.hot_tap_view,
            project_id=COALESCE(excluded.project_id, pqr_records.project_id)
        """, (
            req.pqr_number, req.pwps_id, req.project_id, req.standard, req.manufacturing_type, req.application_method, req.category,
            req.pipe_od_mm, req.wall_thickness_mm, req.base_metal_1, req.base_metal_2,
            req.welding_process, req.position, req.progression, json.dumps({"class": req.filler_metal_class, "group": req.filler_group}),
            req.heat_input_min, req.heat_input_max, req.max_interpass_c, req.min_preheat_c,
            1 if req.pwht_applied else 0, req.pwht_notes, json.dumps(req.test_results), json.dumps(range_snapshot),
            1 if req.backgouged_root else 0, 1 if req.backing_used else 0, req.joint_type,
            req.hot_tap_fitting, req.hot_tap_view,
            req.certified_by, req.certified_date
        ))
        conn.commit()
        return {"success": True, "pqr_number": req.pqr_number, "message": f"{req.pqr_number} Onaylı PQR Arşivine Kaydedildi."}
    except (sqlite3.Error, ValueError, TypeError) as e:
        conn.rollback()
        raise_db_http_error(e, "PQR kaydı")
    finally:
        conn.close()


@router.post("/register")
def register_pqr(req: RegisterPQRRequest):
    """
    Başarılı PQR testleri onaylandığında pWPS ve PQR'ı tek transaction'da tesciller.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        project = None
        if req.project_id is not None:
            project = cursor.execute("SELECT * FROM projects WHERE id = ?", (req.project_id,)).fetchone()
            if not project:
                raise HTTPException(status_code=404, detail="Proje bulunamadı.")

        failures = _collect_test_failures(req.pqr.test_results)
        if failures and not (req.override_reason or "").strip():
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "PQR test sonuçlarında RED (FAIL) alan numuneler var; tescil için gerekçe girilmelidir.",
                    "failures": failures,
                },
            )
        registration_note = None
        if failures:
            registration_note = "ŞARTLI TESCİL GEREKÇESİ: " + (req.override_reason or "").strip()

        pwps_req = req.pwps
        pqr_req = req.pqr
        project_code = project["project_code"] if project else None
        auto_pwps_number = not (pwps_req.doc_number or "").strip()
        auto_pqr_number = not (pqr_req.pqr_number or "").strip()

        # QW-403.9: pWPS'te tek paso > 13 mm ise PQR aralık anlık görüntüsü 1.1T olmalı
        has_single_pass_over_13mm = any(
            (float(getattr(p, "layer_thickness_mm", 0.0) or 0.0) > 13.0) 
            for p in (pwps_req.passes or [])
        )

        pwps_id = None
        pqr_id = None
        for _attempt in range(3):
            if auto_pwps_number:
                pwps_req.doc_number = next_document_number(conn, "pwps", project_code=project_code)
            if auto_pqr_number:
                pqr_req.pqr_number = next_document_number(conn, "pqr", project_code=project_code)
            try:
                pwps_id = _upsert_pwps_record(cursor, pwps_req, req.project_id)

                # Qualified range snapshot (kayıt anındaki kapsam)
                if pqr_req.standard.startswith("API"):
                    t_rng = get_api1104_qualified_thickness_range(
                        tested_t_mm=pqr_req.wall_thickness_mm,
                        category=pqr_req.category,
                        application_method=pqr_req.application_method,
                        standard_route=pqr_req.standard_route or "section_5",
                    )
                    d_rng = get_api1104_qualified_diameter_range(
                        tested_d_mm=pqr_req.pipe_od_mm,
                        application_method=pqr_req.application_method,
                        standard_route=pqr_req.standard_route or "section_5",
                    )
                    range_snapshot = {
                        "thickness": t_rng["display_range"],
                        "diameter": d_rng["display_range"],
                        "base_metal": f"Nominal SMYS <= {pqr_req.base_metal_1}",
                        "filler_metal": pqr_req.filler_metal_class,
                        "position": (
                            "Fixed (5G) qualifies Roll (1G); diameter is non-essential in Section 5"
                            if "5G" in pqr_req.position
                            else pqr_req.position
                        ),
                    }
                else:
                    asme_rng = get_asme_test_specimens_and_range(
                        coupon_thickness_t_mm=pqr_req.wall_thickness_mm,
                        single_pass_over_13mm=has_single_pass_over_13mm
                    )
                    range_snapshot = {
                        "thickness": asme_rng["qualified_thickness_range"]["display"],
                        "diameter": "All Diameters",
                        "base_metal": pqr_req.base_metal_1,
                        "position": "All Positions",
                    }

                status_val = "CONDITIONAL" if failures else "REGISTERED"

                cursor.execute(
                    """
                    INSERT INTO pqr_records (
                        pqr_number, pwps_id, project_id, standard, manufacturing_type, application_method, category,
                        pipe_od_mm, wall_thickness_mm, base_metal_1, base_metal_2,
                        welding_process, position, progression, filler_metal_data,
                        heat_input_min, heat_input_max, max_interpass_c, min_preheat_c,
                        pwht_applied, pwht_notes, test_results_data, qualified_range_data,
                        backgouged_root, backing_used, joint_type, hot_tap_fitting, hot_tap_view,
                        certified_by, certified_date, status, registration_note
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pqr_req.pqr_number, pwps_id, req.project_id, pqr_req.standard, pqr_req.manufacturing_type,
                        pqr_req.application_method, pqr_req.category,
                        pqr_req.pipe_od_mm, pqr_req.wall_thickness_mm, pqr_req.base_metal_1, pqr_req.base_metal_2,
                        pqr_req.welding_process, pqr_req.position, pqr_req.progression,
                        json.dumps({"class": pqr_req.filler_metal_class, "group": pqr_req.filler_group}),
                        pqr_req.heat_input_min, pqr_req.heat_input_max, pqr_req.max_interpass_c, pqr_req.min_preheat_c,
                        1 if pqr_req.pwht_applied else 0, pqr_req.pwht_notes, json.dumps(pqr_req.test_results),
                        json.dumps(range_snapshot),
                        1 if pqr_req.backgouged_root else 0, 1 if pqr_req.backing_used else 0, pqr_req.joint_type,
                        pqr_req.hot_tap_fitting, pqr_req.hot_tap_view,
                        pqr_req.certified_by, pqr_req.certified_date, status_val, registration_note,
                    ),
                )
                pqr_id = cursor.lastrowid
                conn.commit()
                break
            except sqlite3.IntegrityError as ie:
                conn.rollback()
                if not auto_pqr_number:
                    raise HTTPException(
                        status_code=409,
                        detail=f"'{pqr_req.pqr_number}' numarası zaten kayıtlı; farklı bir PQR numarası giriniz.",
                    )
                logger.warning(f"Tescil numara çakışı (deneme {_attempt + 1}/3): {ie}")
                if _attempt == 2:
                    raise HTTPException(
                        status_code=409,
                        detail="Numara çakışması çözülemedi; lütfen tekrar deneyin.",
                    )
                continue

        if pqr_id is None:
            raise HTTPException(status_code=409, detail="Tescil tamamlanamadı; lütfen tekrar deneyin.")

        pqr_row = _get_pqr_row_or_404(conn, pqr_id)
        summary = document_summary_for_pqr(conn, pqr_row)
        return {
            "success": True,
            "pwps_id": pwps_id,
            "doc_number": pwps_req.doc_number,
            "pqr_id": pqr_id,
            "pqr_number": pqr_req.pqr_number,
            "status": status_val,
            "failures": failures,
            "registration_note": registration_note,
            "document_status": summary["status"],
            "document_checklist": summary,
            "message": (
                f"{pqr_req.pqr_number} ve {pwps_req.doc_number} tescillendi "
                f"({'ŞARTLI' if status_val == 'CONDITIONAL' else 'Onaylı'}). "
                + ("Test sonuç raporları henüz yüklenmedi; arşivde 'Rapor Eksik' olarak işaretlendi."
                   if summary["status"] == "EKSIK" else "Belge bütünlüğü: " + summary["status_label"] + ".")
            ),
        }
    except HTTPException:
        conn.rollback()
        raise
    except (sqlite3.Error, ValueError, TypeError) as e:
        conn.rollback()
        raise_db_http_error(e, "PQR tescili")
    finally:
        conn.close()


@router.get("/{pqr_id}/documents")
def list_pqr_documents(pqr_id: int, include_deleted: bool = False):
    conn = get_db_connection()
    try:
        _get_pqr_row_or_404(conn, pqr_id)
        sql = (
            "SELECT id, pqr_id, doc_type, file_name, mime_type, size_bytes, sha256, revision, notes, "
            "replaces_document_id, uploaded_by, is_deleted, deleted_by, deleted_at, delete_reason, created_at "
            "FROM pqr_documents WHERE pqr_id = ?"
        )
        if not include_deleted:
            sql += " AND COALESCE(is_deleted, 0) = 0"
        sql += " ORDER BY id DESC"
        rows = [dict(r) for r in conn.execute(sql, (pqr_id,)).fetchall()]
        for d in rows:
            d["doc_type_label"] = DOC_TYPES.get(d["doc_type"], d["doc_type"])
        return rows
    finally:
        conn.close()


@router.get("/{pqr_id}/documents/checklist")
@router.get("/{pqr_id}/checklist")
def get_pqr_document_checklist(pqr_id: int):
    conn = get_db_connection()
    try:
        pqr_row = _get_pqr_row_or_404(conn, pqr_id)
        return document_summary_for_pqr(conn, pqr_row)
    finally:
        conn.close()


@router.post("/{pqr_id}/documents")
async def upload_pqr_document(
    pqr_id: int,
    file: UploadFile = File(...),
    doc_type: str = Form("other"),
    revision: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    replaces_document_id: Optional[int] = Form(None),
    uploaded_by: Optional[str] = Form(None),
):
    if doc_type not in DOC_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Geçersiz belge türü: '{doc_type}'. Geçerli türler: {', '.join(sorted(DOC_TYPES))}",
        )
    conn = get_db_connection()
    try:
        _get_pqr_row_or_404(conn, pqr_id)
        count = conn.execute(
            "SELECT COUNT(*) FROM pqr_documents WHERE pqr_id = ? AND COALESCE(is_deleted, 0) = 0",
            (pqr_id,),
        ).fetchone()[0]
        if count >= MAX_FILES_PER_PQR:
            raise HTTPException(
                status_code=400,
                detail=f"PQR başına en fazla {MAX_FILES_PER_PQR} aktif belge yüklenebilir.",
            )

        if replaces_document_id is not None:
            prev = conn.execute(
                "SELECT id, is_deleted FROM pqr_documents WHERE id = ? AND pqr_id = ?",
                (replaces_document_id, pqr_id),
            ).fetchone()
            if not prev:
                raise HTTPException(
                    status_code=400,
                    detail="Revizyonu değiştirilecek önceki belge bu PQR'da bulunamadı.",
                )
            if prev["is_deleted"]:
                raise HTTPException(
                    status_code=400,
                    detail="Silinmiş bir belge revizyon kaynağı gösterilemez.",
                )

        # Sınırlı oku: Content-Length atlatılsa (chunked) bile bellekte en fazla MAX+1 tutulur.
        content = await file.read(MAX_FILE_SIZE_BYTES + 1)
        if len(content) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Dosya boyutu {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB sınırını aşıyor.",
            )
        try:
            meta = save_bytes(content, file.filename or "rapor", pqr_docs_dir(pqr_id))
        except StorageError as e:
            raise HTTPException(status_code=400, detail=str(e))

        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO pqr_documents (
                pqr_id, doc_type, file_name, stored_name, file_path, mime_type,
                size_bytes, sha256, revision, notes, replaces_document_id, uploaded_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pqr_id, doc_type, meta["file_name"], meta["stored_name"], meta["file_path"],
                meta["mime_type"], meta["size_bytes"], meta["sha256"], revision, notes,
                replaces_document_id, uploaded_by,
            ),
        )
        conn.commit()
        summary = document_summary_for_pqr(conn, _get_pqr_row_or_404(conn, pqr_id))
        return {
            "success": True,
            "id": cur.lastrowid,
            "doc_type": doc_type,
            "file_name": meta["file_name"],
            "size_bytes": meta["size_bytes"],
            "sha256": meta["sha256"],
            "document_status": summary["status"],
            "message": f"{meta['file_name']} PQR kaydına eklendi.",
        }
    finally:
        conn.close()


@router.get("/{pqr_id}/documents/{document_id}/download")
def download_pqr_document(pqr_id: int, document_id: int, inline: bool = False):
    conn = get_db_connection()
    try:
        _get_pqr_row_or_404(conn, pqr_id)
        row = conn.execute(
            "SELECT * FROM pqr_documents WHERE id = ? AND pqr_id = ?",
            (document_id, pqr_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Belge bulunamadı.")
        doc = dict(row)
        if doc.get("is_deleted"):
            raise HTTPException(status_code=410, detail="Belge silinmiş; dosyası arşivden kaldırıldı.")
        try:
            path = resolve_upload(doc["file_path"])
        except StorageError:
            raise HTTPException(status_code=404, detail="Dosya yolu geçersiz.")
        if not path.exists():
            raise HTTPException(status_code=404, detail="Dosya diskte bulunamadı.")
        disposition = "inline" if inline else "attachment"
        headers = {"Content-Disposition": content_disposition(doc.get("file_name", "rapor"), disposition), "Cache-Control": "no-store"}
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


@router.delete("/{pqr_id}/documents/{document_id}")
def delete_pqr_document(
    pqr_id: int,
    document_id: int,
    reason: Optional[str] = None,
    deleted_by: Optional[str] = None,
):
    conn = get_db_connection()
    try:
        _get_pqr_row_or_404(conn, pqr_id)
        row = conn.execute(
            "SELECT * FROM pqr_documents WHERE id = ? AND pqr_id = ?",
            (document_id, pqr_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Belge bulunamadı.")
        doc = dict(row)
        if doc.get("is_deleted"):
            return {"success": True, "message": "Belge zaten silinmiş durumda."}
        if doc.get("file_path"):
            move_to_trash(doc["file_path"])
        conn.execute(
            """
            UPDATE pqr_documents
            SET is_deleted = 1, deleted_by = ?, deleted_at = ?, delete_reason = ?
            WHERE id = ?
            """,
            (deleted_by, datetime.now().isoformat(timespec="seconds"), reason, document_id),
        )
        conn.commit()
        summary = document_summary_for_pqr(conn, _get_pqr_row_or_404(conn, pqr_id))
        return {
            "success": True,
            "document_status": summary["status"],
            "message": f"{doc.get('file_name', 'Belge')} silindi (künye ve gerekçe denetim izinde saklı).",
        }
    finally:
        conn.close()


def _filtered_pqr_rows(conn: sqlite3.Connection, project_id=None, status=None, doc_status=None,
                      limit: Optional[int] = None, offset: int = 0, q: Optional[str] = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT p.*, pr.project_code AS project_code, pr.project_name AS project_name,
               w.doc_number AS pwps_number
        FROM pqr_records p
        LEFT JOIN projects pr ON pr.id = p.project_id
        LEFT JOIN pwps_records w ON w.id = p.pwps_id
        WHERE 1=1
    """
    params: List[Any] = []
    if project_id is not None:
        sql += " AND p.project_id = ?"
        params.append(project_id)
    if status:
        sql += " AND p.status = ?"
        params.append(status.upper())
    if q and q.strip():
        q_term = f"%{q.strip()}%"
        sql += " AND (p.pqr_number LIKE ? OR p.base_metal_1 LIKE ? OR p.welding_process LIKE ? OR p.certified_by LIKE ?)"
        params.extend([q_term, q_term, q_term, q_term])
    sql += " ORDER BY p.id DESC"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])

    raw_rows = conn.execute(sql, params).fetchall()
    result = []
    for r in raw_rows:
        item = _parse_pqr_json_columns(dict(r))
        summary = document_summary_for_pqr(conn, item)
        item["doc_status"] = summary["status"]
        item["doc_status_label"] = summary["status_label"]
        item["doc_count"] = summary.get("doc_count", 0)
        item["missing_docs_labels"] = summary.get("missing_labels", [])
        if doc_status and item["doc_status"] != doc_status:
            continue
        result.append(item)
    return result


@router.get("/export")
def export_pqrs(
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    doc_status: Optional[str] = None,
    q: Optional[str] = None,
    fmt: str = "csv",
):
    """Filtrelenmiş PQR arşivini CSV veya Excel (xlsx) olarak indirir."""
    conn = get_db_connection()
    try:
        rows = _filtered_pqr_rows(conn, project_id=project_id, status=status, doc_status=doc_status, q=q)
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        if (fmt or "csv").lower() in ("xlsx", "excel"):
            try:
                xlsx_bytes = generate_pqr_xlsx_bytes(rows)
                return Response(
                    content=xlsx_bytes,
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=PQR_Arsiv_{stamp}.xlsx"},
                )
            except RuntimeError:
                raise HTTPException(status_code=400, detail="Excel dışa aktarım için openpyxl kurulu değil; fmt=csv kullanın.")
        
        csv_bytes = generate_pqr_csv_bytes(rows)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=PQR_Arsiv_{stamp}.csv"},
        )
    finally:
        conn.close()


@router.get("/missing-documents")
def list_missing_documents(project_id: Optional[int] = None):
    """Tescilli olup zorunlu test sonuç raporu eksik olan PQR'ların takip listesi."""
    conn = get_db_connection()
    try:
        rows = _filtered_pqr_rows(conn, project_id=project_id)
        missing = [r for r in rows if r.get("status") in ("REGISTERED", "CONDITIONAL", "CERTIFIED") and r.get("doc_status") != "TAM"]
        return {
            "count": len(missing),
            "items": [
                {
                    "pqr_id": r["id"],
                    "pqr_number": r["pqr_number"],
                    "project_id": r.get("project_id"),
                    "project_code": r.get("project_code"),
                    "project_name": r.get("project_name"),
                    "standard": r.get("standard"),
                    "status": r.get("status"),
                    "doc_status": r.get("doc_status"),
                    "doc_count": r.get("doc_count"),
                    "missing_labels": r.get("missing_docs_labels") or [],
                }
                for r in missing
            ],
        }
    finally:
        conn.close()


@router.get("/list")
@router.get("/all")
def list_pqrs(
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    doc_status: Optional[str] = None,
    limit: Optional[str] = None,
    offset: Optional[str] = None,
    q: Optional[str] = None,
):
    """Filtrelenebilir PQR arşivi listesi."""
    conn = get_db_connection()
    try:
        lim = int(limit) if limit and limit.isdigit() else None
        off = int(offset) if offset and offset.isdigit() else 0
        rows = _filtered_pqr_rows(conn, project_id=project_id, status=status, doc_status=doc_status, limit=lim, offset=off, q=q)
        for d in rows:
            d["doc_status_label"] = d.get("doc_status_label") or None
        return rows
    finally:
        conn.close()


@router.get("/{pqr_id}")
def get_pqr(pqr_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    sql = """
        SELECT p.*, pr.project_code AS project_code, pr.project_name AS project_name,
               w.doc_number AS pwps_number
        FROM pqr_records p
        LEFT JOIN projects pr ON pr.id = p.project_id
        LEFT JOIN pwps_records w ON w.id = p.pwps_id
        WHERE {}
    """
    if pqr_id.isdigit():
        cursor.execute(sql.format("p.id = ? OR p.pqr_number = ?"), (int(pqr_id), pqr_id))
    else:
        cursor.execute(sql.format("p.pqr_number = ?"), (pqr_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="PQR kaydı bulunamadı.")
    d = dict(row)
    return _parse_pqr_json_columns(d)


@router.get("/{pqr_id}/pdf")
def download_pqr_pdf(pqr_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    if pqr_id.isdigit():
        cursor.execute("SELECT * FROM pqr_records WHERE id = ? OR pqr_number = ?", (int(pqr_id), pqr_id))
    else:
        cursor.execute("SELECT * FROM pqr_records WHERE pqr_number = ?", (pqr_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="PQR kaydı bulunamadı.")
    
    pqr_data = _parse_pqr_json_columns(dict(row))
    std = str(pqr_data.get("standard", "API 1104"))

    # Numune yerleşim diyagramı için PQR parametrelerinden plan yeniden üretilir
    try:
        _mfg = str(pqr_data.get("manufacturing_type", "") or "").lower()
        _is_plate = ("p" + "laka") in _mfg or "plate" in _mfg
        _is_hot = ("hot" in _mfg or "canlı" in _mfg or "canli" in _mfg)
        _cat = pqr_data.get("category", "Category I")
        _plan_req = SpecimenPlanRequest(
            standard=std,
            manufacturing_type="hot_tap" if _is_hot else "Girth Weld",
            application_method=pqr_data.get("application_method", "manual"),
            standard_route="annex_b" if (_is_hot or _cat == "Annex B") else "section_5",
            category=_cat,
            pipe_od_mm=float(pqr_data.get("pipe_od_mm") or 219.1),
            wall_thickness_mm=float(pqr_data.get("wall_thickness_mm") or 8.18),
            base_metal_1=pqr_data.get("base_metal_1", "X52"),
            product_form="plate" if _is_plate else "pipe",
            hot_tap_fitting=pqr_data.get("hot_tap_fitting") or "split_tee",
            welding_process=pqr_data.get("welding_process", "SMAW"),
        )
        pqr_data["pqr_forecast"] = get_specimen_plan(_plan_req)
        _fit = pqr_data.get("hot_tap_fitting") or "split_tee"
        if _fit == "split_tee":
            if "pad" in _mfg or "ped" in _mfg:
                _fit = "reinforcement_pad"
            elif "saddle" in _mfg or "semer" in _mfg:
                _fit = "saddle"
            elif "encirclement" in _mfg or "tip b" in _mfg or "tam saran" in _mfg:
                _fit = "full_encirclement_sleeve"
            elif "reinforcing_sleeve" in _mfg or "tip a" in _mfg or "açık uçlu" in _mfg:
                _fit = "reinforcing_sleeve"
        if _fit != "split_tee" or _is_hot:
            pqr_data["hot_tap_fitting"] = _fit
    except (TypeError, ValueError, KeyError) as _e:
        logging.warning(f"PQR PDF numune yerleşimi üretilemedi: {_e}")

    pdf_bytes = generate_pqr_pdf(pqr_data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(f"{pqr_data.get('pqr_number', 'PQR')}.pdf")}
    )
