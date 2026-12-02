"""
WPQ / WOPQ Router - Kaynakçı & Kaynak Operatörü Performans Kalifikasyonu (ASME QW-304/305, API 1104 §6/§12.6, ISO 9606-1/14732)
"""

from datetime import date, timedelta
import json
import re
import sqlite3
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from backend.validation import SizeLimitedModel
from backend.engines.wpq_engine import evaluate_wpq, evaluate_continuity, wpq_is_valid_for
from backend.engines.pdf_engine import generate_wpq_certificate_pdf
from backend.database.db import get_db_connection, db_connection

router = APIRouter(prefix="/api/wpq", tags=["WPQ"])


class WpqEvaluateRequest(SizeLimitedModel):
    standard: str = "ASME Section IX"
    welding_process: str = "SMAW"
    position: str = "6G"
    progression: Optional[str] = "vertical_down"
    coupon_thickness_mm: float
    coupon_od_mm: Optional[float] = None
    product_form: Optional[str] = "pipe"
    qualification_role: Optional[str] = "welder"
    backing_used: Optional[bool] = True
    filler_f_number: Optional[str] = None
    equipment_type: Optional[str] = None
    visual_control: Optional[str] = "direct"
    auto_voltage_control: Optional[bool] = False
    auto_joint_tracking: Optional[bool] = False
    test_date: Optional[str] = None
    last_continuity_date: Optional[str] = None
    expiry_date: Optional[str] = None


class WpqSaveRequest(WpqEvaluateRequest):
    welder_id: str
    welder_name: Optional[str] = None
    certified_by: Optional[str] = "IWE Kaynak Mühendisi"


class WpqCheckRequest(SizeLimitedModel):
    wpq_id: int
    position: str
    thickness_mm: float
    od_mm: Optional[float] = None
    welding_process: Optional[str] = "SMAW"
    qualification_role: Optional[str] = None
    backing_used: Optional[bool] = None


class WpqContinuityRequest(SizeLimitedModel):
    continuity_date: Optional[str] = None


def _enrich_row(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    for field in ("qualified_positions", "qualified_summary"):
        if isinstance(d.get(field), str) and d.get(field):
            try:
                d[field] = json.loads(d[field])
            except (json.JSONDecodeError, TypeError):
                pass
    d["continuity"] = evaluate_continuity(
        test_date=d.get("test_date"),
        last_continuity_date=d.get("last_continuity_date"),
        expiry_date=d.get("expiry_date"),
    )
    if not d.get("qualification_role"):
        d["qualification_role"] = "welder"
    return d


def _eval_from_req(req: WpqEvaluateRequest) -> Dict[str, Any]:
    return evaluate_wpq(
        standard=req.standard,
        position=req.position,
        coupon_thickness_mm=req.coupon_thickness_mm,
        coupon_od_mm=req.coupon_od_mm,
        welding_process=req.welding_process,
        progression=req.progression or "vertical_down",
        product_form=req.product_form or "pipe",
        qualification_role=req.qualification_role or "welder",
        backing_used=True if req.backing_used is None else bool(req.backing_used),
        filler_f_number=req.filler_f_number,
        equipment_type=req.equipment_type,
        visual_control=req.visual_control or "direct",
        auto_voltage_control=bool(req.auto_voltage_control),
        auto_joint_tracking=bool(req.auto_joint_tracking),
        test_date=req.test_date,
        last_continuity_date=req.last_continuity_date,
        expiry_date=req.expiry_date,
    )


@router.post("/evaluate")
def wpq_evaluate(req: WpqEvaluateRequest):
    """Test kuponundan kalifiye pozisyon/kalınlık/çap ve operatör kapsamını hesaplar."""
    return _eval_from_req(req)


@router.post("/save")
def wpq_save(req: WpqSaveRequest):
    rng = _eval_from_req(req)
    test_dt = req.test_date or date.today().isoformat()
    cont_dt = req.last_continuity_date or test_dt
    expiry_dt = req.expiry_date or rng["continuity"].get("next_due_date") or (date.today() + timedelta(days=180)).isoformat()
    rng["continuity"] = evaluate_continuity(test_date=test_dt, last_continuity_date=cont_dt, expiry_date=expiry_dt)

    role = "operator" if str(req.qualification_role or "welder").lower() == "operator" else "welder"
    backing_int = 1 if (True if req.backing_used is None else bool(req.backing_used)) else 0
    avc_int = 1 if req.auto_voltage_control else 0
    track_int = 1 if req.auto_joint_tracking else 0

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
        INSERT INTO wpq_records (
            welder_id, welder_name, standard, welding_process, position, progression,
            coupon_thickness_mm, coupon_od_mm, product_form, qualified_positions,
            qualified_thickness_min_mm, qualified_thickness_max_mm,
            qualified_diameter_min_mm, qualified_diameter_max_mm,
            test_date, expiry_date, certified_by, status,
            qualification_role, equipment_type, visual_control,
            auto_voltage_control, auto_joint_tracking, backing_used,
            filler_f_number, last_continuity_date, qualified_summary
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(welder_id, standard, welding_process, position) DO UPDATE SET
            welder_name=excluded.welder_name,
            progression=excluded.progression,
            coupon_thickness_mm=excluded.coupon_thickness_mm,
            coupon_od_mm=excluded.coupon_od_mm,
            product_form=excluded.product_form,
            qualified_positions=excluded.qualified_positions,
            qualified_thickness_min_mm=excluded.qualified_thickness_min_mm,
            qualified_thickness_max_mm=excluded.qualified_thickness_max_mm,
            qualified_diameter_min_mm=excluded.qualified_diameter_min_mm,
            qualified_diameter_max_mm=excluded.qualified_diameter_max_mm,
            test_date=excluded.test_date,
            expiry_date=excluded.expiry_date,
            certified_by=excluded.certified_by,
            qualification_role=excluded.qualification_role,
            equipment_type=excluded.equipment_type,
            visual_control=excluded.visual_control,
            auto_voltage_control=excluded.auto_voltage_control,
            auto_joint_tracking=excluded.auto_joint_tracking,
            backing_used=excluded.backing_used,
            filler_f_number=excluded.filler_f_number,
            last_continuity_date=excluded.last_continuity_date,
            qualified_summary=excluded.qualified_summary
        """, (
            req.welder_id, req.welder_name, req.standard, req.welding_process, req.position,
            req.progression, req.coupon_thickness_mm, req.coupon_od_mm, req.product_form or "pipe",
            json.dumps(rng["qualified_positions"]),
            rng["qualified_thickness_min_mm"], rng["qualified_thickness_max_mm"],
            rng["qualified_diameter_min_mm"], rng["qualified_diameter_max_mm"],
            test_dt, expiry_dt, req.certified_by, "QUALIFIED",
            role, req.equipment_type, req.visual_control or "direct",
            avc_int, track_int, backing_int,
            req.filler_f_number, cont_dt, json.dumps(rng),
        ))
        conn.commit()
        return {"success": True, "welder_id": req.welder_id, "qualified": rng}
    except (sqlite3.Error, ValueError, TypeError) as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        conn.close()


@router.get("/list")
def wpq_list():
    with db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM wpq_records ORDER BY id DESC")
        return [_enrich_row(r) for r in cur.fetchall()]


@router.get("/{wpq_id}")
def wpq_get(wpq_id: int):
    with db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM wpq_records WHERE id = ?", (wpq_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="WPQ kaydı bulunamadı.")
    return _enrich_row(row)


@router.post("/check")
def wpq_check(req: WpqCheckRequest):
    with db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM wpq_records WHERE id = ?", (req.wpq_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="WPQ kaydı bulunamadı.")
    d = _enrich_row(row)
    return wpq_is_valid_for(
        d,
        req.position,
        req.thickness_mm,
        req.od_mm,
        req.welding_process or "SMAW",
        qualification_role=req.qualification_role,
        backing_used=req.backing_used,
    )


@router.post("/{wpq_id}/continuity")
def wpq_update_continuity(wpq_id: int, req: Optional[WpqContinuityRequest] = None):
    """6 aylık kaynakçı / operatör süreklilik onayını günceller (+180 gün)."""
    cont_str = (req.continuity_date if req and req.continuity_date else date.today().isoformat()).strip()[:10]
    try:
        base_dt = date.fromisoformat(cont_str)
    except ValueError:
        raise HTTPException(status_code=400, detail="Geçersiz tarih formatı (YYYY-MM-DD bekleniyor).")
    new_expiry = (base_dt + timedelta(days=180)).isoformat()

    with db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM wpq_records WHERE id = ?", (wpq_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="WPQ kaydı bulunamadı.")
        cur.execute(
            "UPDATE wpq_records SET last_continuity_date = ?, expiry_date = ? WHERE id = ?",
            (base_dt.isoformat(), new_expiry, wpq_id),
        )
        conn.commit()
    return {
        "success": True,
        "wpq_id": wpq_id,
        "last_continuity_date": base_dt.isoformat(),
        "expiry_date": new_expiry,
        "continuity": evaluate_continuity(last_continuity_date=base_dt.isoformat(), expiry_date=new_expiry),
    }


@router.get("/{wpq_id}/pdf")
def wpq_export_pdf(wpq_id: int):
    """Resmi WPQ / WOPQ kalifikasyon sertifikasını PDF olarak indirir."""
    with db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM wpq_records WHERE id = ?", (wpq_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="WPQ kaydı bulunamadı.")
    rec = _enrich_row(row)
    pdf_bytes = generate_wpq_certificate_pdf(rec)
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(rec.get("welder_id") or wpq_id))
    prefix = "WOPQ" if rec.get("qualification_role") == "operator" else "WPQ"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{prefix}_{safe_id}.pdf"'},
    )


@router.delete("/{wpq_id}")
def wpq_delete(wpq_id: int):
    with db_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM wpq_records WHERE id = ?", (wpq_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="WPQ kaydı bulunamadı.")
        conn.commit()
    return {"success": True, "deleted_id": wpq_id}
