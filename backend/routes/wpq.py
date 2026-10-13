"""
WPQ Router - Kaynakçı Performans Kalifikasyonu (ASME QW-300 / API 1104 Kısım 6)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.validation import SizeLimitedModel
from typing import Optional, List, Dict, Any
import json
import sqlite3
from backend.engines.wpq_engine import evaluate_wpq, wpq_is_valid_for
from backend.database.db import get_db_connection

router = APIRouter(prefix="/api/wpq", tags=["WPQ"])


class WpqEvaluateRequest(SizeLimitedModel):
    standard: str = "ASME Section IX"
    welding_process: str = "SMAW"
    position: str = "6G"
    progression: Optional[str] = "vertical_down"
    coupon_thickness_mm: float
    coupon_od_mm: Optional[float] = None
    product_form: Optional[str] = "pipe"


class WpqSaveRequest(WpqEvaluateRequest):
    welder_id: str
    welder_name: Optional[str] = None
    test_date: Optional[str] = None
    expiry_date: Optional[str] = None
    certified_by: Optional[str] = "IWE Kaynak Mühendisi"


class WpqCheckRequest(SizeLimitedModel):
    wpq_id: int
    position: str
    thickness_mm: float
    od_mm: Optional[float] = None
    welding_process: Optional[str] = "SMAW"


@router.post("/evaluate")
def wpq_evaluate(req: WpqEvaluateRequest):
    """Test kuponundan kalifiye pozisyon/kalınlık/çap aralığını hesaplar."""
    return evaluate_wpq(
        standard=req.standard, position=req.position,
        coupon_thickness_mm=req.coupon_thickness_mm, coupon_od_mm=req.coupon_od_mm,
        welding_process=req.welding_process, progression=req.progression or "vertical_down",
        product_form=req.product_form or "pipe",
    )


@router.post("/save")
def wpq_save(req: WpqSaveRequest):
    rng = evaluate_wpq(
        standard=req.standard, position=req.position,
        coupon_thickness_mm=req.coupon_thickness_mm, coupon_od_mm=req.coupon_od_mm,
        welding_process=req.welding_process, progression=req.progression or "vertical_down",
        product_form=req.product_form or "pipe",
    )
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
        INSERT INTO wpq_records (
            welder_id, welder_name, standard, welding_process, position, progression,
            coupon_thickness_mm, coupon_od_mm, product_form, qualified_positions,
            qualified_thickness_min_mm, qualified_thickness_max_mm,
            qualified_diameter_min_mm, qualified_diameter_max_mm,
            test_date, expiry_date, certified_by, status
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(welder_id, standard, welding_process, position) DO UPDATE SET
            welder_name=excluded.welder_name,
            qualified_positions=excluded.qualified_positions,
            qualified_thickness_min_mm=excluded.qualified_thickness_min_mm,
            qualified_thickness_max_mm=excluded.qualified_thickness_max_mm,
            qualified_diameter_min_mm=excluded.qualified_diameter_min_mm,
            qualified_diameter_max_mm=excluded.qualified_diameter_max_mm,
            test_date=excluded.test_date, expiry_date=excluded.expiry_date
        """, (
            req.welder_id, req.welder_name, req.standard, req.welding_process, req.position,
            req.progression, req.coupon_thickness_mm, req.coupon_od_mm, req.product_form or "pipe",
            json.dumps(rng["qualified_positions"]),
            rng["qualified_thickness_min_mm"], rng["qualified_thickness_max_mm"],
            rng["qualified_diameter_min_mm"], rng["qualified_diameter_max_mm"],
            req.test_date, req.expiry_date, req.certified_by, "QUALIFIED",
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
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM wpq_records ORDER BY id DESC")
    rows = []
    for r in cur.fetchall():
        d = dict(r)
        if d.get("qualified_positions"):
            try:
                d["qualified_positions"] = json.loads(d["qualified_positions"])
            except (json.JSONDecodeError, TypeError):
                pass
        rows.append(d)
    conn.close()
    return rows


@router.get("/{wpq_id}")
def wpq_get(wpq_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM wpq_records WHERE id = ?", (wpq_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="WPQ kaydı bulunamadı.")
    d = dict(row)
    if d.get("qualified_positions"):
        try:
            d["qualified_positions"] = json.loads(d["qualified_positions"])
        except (json.JSONDecodeError, TypeError):
            pass
    return d


@router.post("/check")
def wpq_check(req: WpqCheckRequest):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM wpq_records WHERE id = ?", (req.wpq_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="WPQ kaydı bulunamadı.")
    d = dict(row)
    if d.get("qualified_positions"):
        try:
            d["qualified_positions"] = json.loads(d["qualified_positions"])
        except (json.JSONDecodeError, TypeError):
            pass
    return wpq_is_valid_for(d, req.position, req.thickness_mm, req.od_mm, req.welding_process or "SMAW")
