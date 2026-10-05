"""
PQR Router - Module 2
Handles PQR destructive test lists, 2D/3D cutting layouts, test result evaluation,
and registered PQR database archiving (proje bazlı tescil + kanıt belgeleri).
"""

from fastapi import APIRouter, Body, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from backend.validation import SizeLimitedModel
from typing import List, Optional, Dict, Any
import csv
import io
import json
import logging
import sqlite3
from datetime import datetime
from backend.engines.api1104_engine import (
    get_api1104_test_specimens, 
    get_api1104_qualified_thickness_range, 
    get_api1104_qualified_diameter_range
)
from backend.engines.asme_engine import (
    get_asme_test_specimens_and_range,
    generate_asme_specimen_locations
)
from backend.engines.pdf_engine import generate_asme_qw483_pqr_pdf, generate_api1104_pqr_pdf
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
    StorageError,
    content_disposition,
    move_to_trash,
    pqr_docs_dir,
    resolve_upload,
    save_bytes,
)
from backend.routes.pwps import SavePWPSRequest
import math

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pqr", tags=["PQR"])

KERF_MM = 4.0
MIN_GAP_MM = 5.0


def compute_fit_check(layout_coordinates, pipe_od_mm, product_form="pipe"):
    """Numunelerin alınma yerine sığıp sığmadığı geometrik ön kontrolü.

    Boru: çevre uzunluğu C=pi*OD ile numune genişlikleri toplamı
    (genişlik + kesme payı + min aralık) karşılaştırılır. En küçük açısal
    aralık da çakışma rozeti için raporlanır. Plaka: kupon boyu varsayımı
    (600 mm) ile numune boyları toplamı kontrol edilir. Standart adedi
    değiştirmez, sadece kesim fizibilite uyarısı üretir.
    """
    try:
        coords = list(layout_coordinates or [])
        if not coords:
            return {"status": "UNKNOWN", "message": "Yerleşim koordinatı yok."}
        if (product_form or "pipe") == "plate":
            need = sum(float((c.get("dimensions") or {}).get("width_mm") or (c.get("dimensions") or {}).get("reduced_width_mm") or 25.4) + KERF_MM for c in coords if "discard" not in str(c.get("shape_type", "")).lower())
            avail = 600.0
            ok = need <= avail
            return {
                "status": "PASS" if ok else "FAIL",
                "available_mm": round(avail, 1),
                "required_mm": round(need, 1),
                "message": "Plaka kupon boyu yeterli." if ok else f"Plaka kupon boyu yetersiz: gerekli ~{need:.0f} mm > mevcut ~{avail:.0f} mm.",
            }
        od = float(pipe_od_mm or 0)
        if od <= 0:
            return {"status": "UNKNOWN", "message": "OD bilinmiyor."}
        circ = math.pi * od
        widths = []
        for c in coords:
            d = c.get("dimensions") or {}
            w = float(d.get("width_mm") or d.get("reduced_width_mm") or 25.4)
            widths.append(w)
        need = sum(w + KERF_MM + MIN_GAP_MM for w in widths)
        angs = sorted([float(c.get("angle_deg", 0) or 0) % 360 for c in coords])
        min_gap_deg = 360.0
        for i in range(len(angs)):
            gap = (angs[(i + 1) % len(angs)] - angs[i]) % 360
            if gap < 1e-9:
                gap = 0.0
            min_gap_deg = min(min_gap_deg, gap)
        min_arc = circ * min_gap_deg / 360.0 if angs else circ
        max_w = max(widths) if widths else 0
        ok = need <= circ and min_arc >= (max_w + KERF_MM)
        if ok:
            return {
                "status": "PASS",
                "available_mm": round(circ, 1),
                "required_mm": round(need, 1),
                "min_arc_mm": round(min_arc, 1),
                "message": f"Çevre yeterli (C={circ:.0f} mm, gerekli ~{need:.0f} mm).",
            }
        detail = f"C={circ:.0f} mm, gerekli ~{need:.0f} mm; en dar yay {min_arc:.0f} mm."
        if od < 60.3:
            detail += " OD < 60.3 mm ise 2 adet deneme kaynağı gerekir (Table 3)."
        return {
            "status": "FAIL",
            "available_mm": round(circ, 1),
            "required_mm": round(need, 1),
            "min_arc_mm": round(min_arc, 1),
            "message": f"Kadran çakışma riski: {detail}",
        }
    except (ValueError, TypeError) as e:
        return {"status": "UNKNOWN", "message": f"Hesaplanamadı: {e}"}

class SpecimenPlanRequest(SizeLimitedModel):
    standard: str = "API 1104"
    manufacturing_type: str = "Girth Weld"
    application_method: str = "manual"
    standard_route: str = "section_5"
    category: str = "Category I"
    pipe_od_mm: float = 219.1
    wall_thickness_mm: float = 8.18
    base_metal_1: str = "X52"
    rt_ut_substitution: bool = False
    side_bend_substitution: Optional[bool] = False
    product_form: Optional[str] = "pipe"
    hot_tap_fitting: Optional[str] = "split_tee"
    hot_tap_view: Optional[str] = None
    fitting_thickness_mm: Optional[float] = 9.5
    welding_process: Optional[str] = "SMAW"
    repair_type: Optional[str] = "full_thickness"  # Section 10: full_thickness|internal_partial|external_partial|cover_pass|back_weld

class SavePQRRequest(SizeLimitedModel):
    pqr_number: str
    pwps_id: Optional[int] = None
    project_id: Optional[int] = None
    standard: str
    manufacturing_type: str
    hot_tap_fitting: Optional[str] = "split_tee"
    fitting_thickness_mm: Optional[float] = 9.5
    application_method: str
    standard_route: Optional[str] = "section_5"
    category: str
    pipe_od_mm: float
    wall_thickness_mm: float
    base_metal_1: str
    base_metal_2: Optional[str] = None
    welding_process: str
    position: str
    progression: str
    filler_metal_class: str
    filler_group: Optional[int] = 3
    heat_input_min: Optional[float] = 0.9
    heat_input_max: Optional[float] = 1.3
    max_interpass_c: Optional[float] = 180.0
    min_preheat_c: Optional[float] = 20.0
    pwht_applied: bool = False
    pwht_notes: Optional[str] = None
    backgouged_root: bool = False
    backing_used: bool = False
    joint_type: Optional[str] = "Single-V"
    test_results: Dict[str, Any]
    certified_by: Optional[str] = "IWE Kaynak Mühendisi"
    certified_date: Optional[str] = "2026-09-13"


class RegisterPQRRequest(SizeLimitedModel):
    """pWPS + PQR atomik tescili. Testler başarısızsa gerekçeli override zorunludur."""
    project_id: Optional[int] = None
    pwps: SavePWPSRequest
    pqr: SavePQRRequest
    override_reason: Optional[str] = None


def _collect_test_failures(test_results: Any) -> List[str]:
    """Test sonuç ağacında FAIL durumlu kayıtları toplar (iç içe dict/list destekli)."""
    failures: List[str] = []

    def walk(node: Any, path: str = "") -> None:
        if isinstance(node, dict):
            status = str(node.get("status", "")).upper()
            if status == "FAIL":
                note = node.get("evaluation_note") or node.get("note") or "Kabul sınırı aşıldı"
                failures.append(f"{path or node.get('test_type', 'test')}: {note}")
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    walk(v, f"{path}.{k}" if path else str(k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    walk(test_results)
    return failures


def _get_pqr_row_or_404(conn, pqr_id: int) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM pqr_records WHERE id = ?", (pqr_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="PQR kaydı bulunamadı.")
    return dict(row)


def _upsert_pwps_record(cursor, req: SavePWPSRequest, project_id: Optional[int]) -> Optional[int]:
    cursor.execute("""
    INSERT INTO pwps_records (
        doc_number, standard, manufacturing_type, application_method, category,
        pipe_nps, pipe_od_mm, pipe_od_in, wall_thickness_mm, wall_thickness_in,
        base_metal_1, base_metal_2, joint_type, bevel_angle, root_face_mm, root_gap_mm,
        welding_process, position, progression, passes_data, author, project_id, status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'REGISTERED')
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
        status='REGISTERED'
    """, (
        req.doc_number, req.standard, req.manufacturing_type, req.application_method, req.category,
        req.pipe_nps, req.pipe_od_mm, req.pipe_od_in, req.wall_thickness_mm, req.wall_thickness_in,
        req.base_metal_1, req.base_metal_2, req.joint_type, req.bevel_angle, req.root_face_mm, req.root_gap_mm,
        req.welding_process, req.position, req.progression,
        json.dumps([p.model_dump() for p in req.passes]), req.author, project_id
    ))
    row = cursor.execute("SELECT id FROM pwps_records WHERE doc_number = ?", (req.doc_number,)).fetchone()
    return int(row[0]) if row else None

@router.post("/specimen-plan")
def get_specimen_plan(req: SpecimenPlanRequest):
    """
    Computes required destructive test specimens and 3D clock quadrant coordinates.
    """
    smys_val = 42.0
    for mat in API5L_MATERIALS:
        if mat["grade"] == req.base_metal_1:
            smys_val = mat["smys_ksi"]
            break

    if req.product_form == "plate":
        if req.standard.startswith("API"):
            raise HTTPException(
                status_code=400,
                detail="API 1104 standardı plaka kaynağını kapsamaz (yalnızca boru ve boru bağlantıları). Lütfen standardı ASME Section IX olarak seçiniz."
            )
        req_impact = (req.category in ["Category II", "Toughness Required"])
        plan = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            impact_testing_required=req_impact,
            product_form="plate",
            side_bend_substitution=bool(req.side_bend_substitution),
            welding_process=req.welding_process or "SMAW"
        )
        plan["product_form"] = "plate"
        plan["layout_coordinates"] = generate_asme_specimen_locations(
            coupon_thickness_T_mm=req.wall_thickness_mm,
            pipe_od_mm=req.pipe_od_mm,
            product_form="plate",
            impact_testing_required=req_impact,
            side_bend_substitution=bool(req.side_bend_substitution)
        )
        t_min = plan["qualified_thickness_range"]["min_base_metal_mm"]
        t_max = plan["qualified_thickness_range"]["max_base_metal_mm"]
        t_range = {
            "min_mm": t_min,
            "max_mm": t_max,
            "display_range": plan["qualified_thickness_range"]["display"],
            "rule_basis": plan["rule_basis"]
        }
        d_range = {
            "min_mm": None,
            "max_mm": None,
            "display_range": "Uygulanmaz (Plaka)",
            "rule_basis": "Plaka kaynağı için çap sınırlaması yoktur."
        }
        plan["qualified_ranges"] = {
            "thickness": t_range,
            "diameter": d_range
        }
        plan["fit_check"] = compute_fit_check(plan.get("layout_coordinates"), req.pipe_od_mm, "plate")
        return plan
    if req.standard.startswith("API"):
        is_annex_b = (req.category == "Annex B" or req.standard_route == "annex_b" or req.manufacturing_type == "hot_tap")
        plan = get_api1104_test_specimens(
            od_mm=req.pipe_od_mm,
            wall_thickness_mm=req.wall_thickness_mm,
            smys_ksi=smys_val,
            application_method=req.application_method,
            rt_ut_substitution=req.rt_ut_substitution,
            is_category_2=(req.category == "Category II"),
        is_annex_b=is_annex_b,
        standard_route=req.standard_route,
        hot_tap_fitting=req.hot_tap_fitting or "split_tee",
        manufacturing_type=req.manufacturing_type,
        hot_tap_view=(req.hot_tap_view or "").lower() or None,
        is_repair=(req.manufacturing_type == "repair_weld" or req.standard_route == "section_10"),
        repair_type=req.repair_type or "full_thickness"
    )
        t_range = get_api1104_qualified_thickness_range(
            tested_t_mm=req.wall_thickness_mm, 
            category=req.category,
            application_method=req.application_method,
            standard_route=req.standard_route
        )
        d_range = get_api1104_qualified_diameter_range(
            tested_d_mm=req.pipe_od_mm,
            application_method=req.application_method,
            standard_route=req.standard_route
        )
        plan["qualified_ranges"] = {
            "thickness": t_range,
            "diameter": d_range
        }
    else:
        req_impact = (req.category in ["Category II", "Toughness Required"])
        plan = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            impact_testing_required=req_impact,
            product_form="pipe",
            pipe_od_mm=req.pipe_od_mm,
            side_bend_substitution=bool(req.side_bend_substitution),
            welding_process=req.welding_process or "SMAW"
        )
        product_form = getattr(req, "product_form", "pipe") or "pipe"
        plan["product_form"] = product_form
        plan["layout_coordinates"] = generate_asme_specimen_locations(
            coupon_thickness_T_mm=req.wall_thickness_mm,
            pipe_od_mm=req.pipe_od_mm,
            product_form=product_form,
            impact_testing_required=req_impact,
            side_bend_substitution=bool(req.side_bend_substitution)
        )
        t_range = {
            "min_mm": plan["qualified_thickness_range"]["min_base_metal_mm"],
            "max_mm": plan["qualified_thickness_range"]["max_base_metal_mm"],
            "display_range": plan["qualified_thickness_range"]["display"],
            "rule_basis": plan["rule_basis"]
        }
        d_range = {
            "min_mm": None,
            "max_mm": None,
            "display_range": "Tüm Çaplar (QW-211/Table QW-451.1)",
            "rule_basis": "ASME Sec IX: Prosedür kalifikasyonunda boru çapı değişken değildir (Tüm çaplar kapsanır)."
        }
        plan["qualified_ranges"] = {
            "thickness": t_range,
            "diameter": d_range
        }
    plan["fit_check"] = compute_fit_check(
        plan.get("layout_coordinates"),
        req.pipe_od_mm,
        getattr(req, "product_form", "pipe") or "pipe",
    )
    return plan

@router.post("/evaluate-tensile")
def evaluate_tensile(
    smts_mpa: float,
    observed_strength_mpa: float,
    break_location: str  # 'Weld Metal' or 'Base Metal'
):
    """
    API 1104 Section 5.6.2.3 Acceptance Criteria for Tensile Strength.
    """
    loc_clean = (break_location or "").lower().replace("_", " ").strip()
    is_base_metal = "base" in loc_clean

    if is_base_metal:
        threshold = smts_mpa * 0.95
        is_pass = observed_strength_mpa >= threshold
        note = (
            f"Kabul: Ana malzemede koptu ve mukavemet ({observed_strength_mpa} MPa) "
            f"minimum sınır olan %95 SMTS ({threshold:.1f} MPa) üzerindedir."
            if is_pass else
            f"RED: Ana malzemede koptu ancak mukavemet ({observed_strength_mpa} MPa) "
            f"%95 SMTS ({threshold:.1f} MPa) değerinin altındadır!"
        )
    else:
        threshold = smts_mpa
        is_pass = observed_strength_mpa >= threshold
        note = (
            f"Kabul: Kaynak dikişinde koptu ve mukavemet ({observed_strength_mpa} MPa) "
            f"SMTS ({threshold} MPa) üzerindedir."
            if is_pass else
            f"RED: Kaynak dikişinde koptu ve mukavemet ({observed_strength_mpa} MPa) "
            f"SMTS ({threshold} MPa) altında kaldı. Yeniden kaynak ve test gerekir!"
        )

    return {
        "is_pass": is_pass,
        "smts_mpa": smts_mpa,
        "observed_strength_mpa": observed_strength_mpa,
        "threshold_mpa": round(threshold, 1),
        "break_location": "Base Metal" if is_base_metal else "Weld Metal",
        "note": note
    }

class EvaluateTestRequest(SizeLimitedModel):
    test_type: str
    measured_val: Optional[float] = None
    value: Optional[float] = None
    flaw_size_mm: Optional[float] = None
    base_metal: Optional[str] = "X52"
    break_location: Optional[str] = "weld"
    specimen_thickness_mm: Optional[float] = None
    smys_min: Optional[float] = None
    standard: Optional[str] = "API 1104"

@router.post("/evaluate-test")
def evaluate_test(req: EvaluateTestRequest):
    """
    Evaluates a single PQR destructive test against API 1104 / ASME limits.
    Covers Tensile (§5.6.2), Nick-Break (§5.6.3), Guided-Bend (§5.6.4), Charpy, and Hardness tests.
    """
    test_type = req.test_type
    t_type = (test_type or "").strip().lower()
    measured_val = req.measured_val if req.measured_val is not None else (
        req.value if req.value is not None else (
            req.flaw_size_mm if req.flaw_size_mm is not None else 0.0
        )
    )
    base_metal = req.base_metal or "X52"
    break_location = req.break_location or "weld"
    specimen_thickness_mm = req.specimen_thickness_mm

    smts = req.smys_min if req.smys_min is not None else 455.0  # MPa
    if req.smys_min is None:
        for m in API5L_MATERIALS:
            if m["grade"] == base_metal:
                smts = m["smts_mpa"]
                break
        for m in ASME_MATERIALS:
            if m.get("spec") == base_metal or m.get("name") == base_metal or base_metal in m.get("spec", ""):
                smts = m.get("su_mpa", 455.0)
                break

    loc_clean = (break_location or "").lower().replace("_", " ").strip()
    is_base_metal = "base" in loc_clean

    if t_type == "tensile":
        if is_base_metal:
            threshold = smts * 0.95
            if measured_val < threshold:
                status = "FAIL"
                note = f"Ana metalde kopma: Ölçülen ({measured_val} MPa) < 0.95*SMTS ({threshold:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153 uyarınca RED."
            else:
                status = "PASS"
                note = f"Ana metalde kopma ve >= 0.95*SMTS ({threshold:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153(b) uyarınca KABUL."
        else:
            threshold = smts
            if measured_val < smts:
                status = "FAIL"
                note = f"Kaynak metalinde kopma: Ölçülen ({measured_val} MPa) < SMTS ({smts:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153(a) uyarınca RED."
            else:
                status = "PASS"
                note = f"Kaynak metalinde kopma ve >= SMTS ({smts:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153(a) uyarınca KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold_mpa": round(threshold, 1),
            "break_location": "Base Metal" if is_base_metal else "Weld Metal",
            "evaluation_note": note
        }

    elif t_type in ["bend", "root_bend", "face_bend", "side_bend"]:
        # API 1104 §5.6.4.3 & ASME Section IX QW-163:
        # Cracks/open defects must not exceed 3.0 mm (1/8 in.) or t/2 (whichever is smaller per API 1104).
        limit = 3.0
        if specimen_thickness_mm and (specimen_thickness_mm / 2.0) < limit:
            limit = round(specimen_thickness_mm / 2.0, 2)
        if measured_val > limit:
            status = "FAIL"
            note = f"Eğme testi çatlak/açık kusur boyutu ({measured_val} mm) izin verilen maks. {limit} mm (1/8 in.) sınırını aşmıştır! API 1104 §5.6.4.3 / ASME QW-163 uyarınca RED."
        else:
            status = "PASS"
            note = f"Eğme testi çatlak/açık kusur boyutu ({measured_val} mm) <= {limit} mm limitindedir. API 1104 §5.6.4.3 / ASME QW-163 uyarınca KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": limit,
            "unit": "mm",
            "evaluation_note": note
        }

    elif t_type == "nick_break":
        # API 1104 §5.6.3.3: Slag inclusions / gas pockets greatest dimension <= 1.6 mm (1/16 in.)
        limit = 1.6
        if measured_val > limit:
            status = "FAIL"
            note = f"Nick-Break kusur boyutu ({measured_val} mm) izin verilen maks. {limit} mm (1/16 in.) sınırını aşmıştır! API 1104 §5.6.3.3 uyarınca RED."
        else:
            status = "PASS"
            note = f"Nick-Break kusur boyutu ({measured_val} mm) <= {limit} mm. Kırılma yüzeyi temiz ve tam nüfuziyetli. API 1104 §5.6.3.3 uyarınca KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": limit,
            "unit": "mm",
            "evaluation_note": note
        }

    elif t_type in ["charpy", "impact", "cvn", "charpy_v_notch"]:
        min_energy = 27.0
        if measured_val < min_energy:
            status = "FAIL"
            note = f"Charpy darbe enerjisi ({measured_val} J) zorunlu minimum {min_energy} J tokluk şartının altındadır! RED."
        else:
            status = "PASS"
            note = f"Charpy darbe enerjisi ({measured_val} J) >= {min_energy} J. Tokluk şartı sağlandı. KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": min_energy,
            "unit": "Joule",
            "evaluation_note": note
        }

    elif t_type in ["hardness", "macro_hardness"]:
        max_hv = 350.0
        if measured_val > max_hv:
            status = "FAIL"
            note = f"HV10 mikrosertlik değeri ({measured_val} HV), izin verilen maks. {max_hv} HV sınırını aşmıştır! HICC çatlak riski nedeniyle API 1104 Tablo B.4 uyarınca RED."
        else:
            status = "PASS"
            note = f"HV10 mikrosertlik değeri ({measured_val} HV) <= {max_hv} HV. API 1104 Tablo B.4 sertlik kriteri sağlandı. KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": max_hv,
            "unit": "HV10",
            "evaluation_note": note
        }

    else:
        raise HTTPException(
            status_code=400,
            detail=f"Desteklenmeyen test türü: '{test_type}'. Desteklenen testler: tensile, bend, root_bend, face_bend, side_bend, nick_break, charpy, hardness."
        )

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
            backgouged_root, backing_used, joint_type,
            certified_by, certified_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(pqr_number) DO UPDATE SET
            standard=excluded.standard,
            pipe_od_mm=excluded.pipe_od_mm,
            wall_thickness_mm=excluded.wall_thickness_mm,
            test_results_data=excluded.test_results_data,
            qualified_range_data=excluded.qualified_range_data,
            backgouged_root=excluded.backgouged_root,
            backing_used=excluded.backing_used,
            joint_type=excluded.joint_type,
            project_id=COALESCE(excluded.project_id, pqr_records.project_id)
        """, (
            req.pqr_number, req.pwps_id, req.project_id, req.standard, req.manufacturing_type, req.application_method, req.category,
            req.pipe_od_mm, req.wall_thickness_mm, req.base_metal_1, req.base_metal_2,
            req.welding_process, req.position, req.progression, json.dumps({"class": req.filler_metal_class, "group": req.filler_group}),
            req.heat_input_min, req.heat_input_max, req.max_interpass_c, req.min_preheat_c,
            1 if req.pwht_applied else 0, req.pwht_notes, json.dumps(req.test_results), json.dumps(range_snapshot),
            1 if req.backgouged_root else 0, 1 if req.backing_used else 0, req.joint_type,
            req.certified_by, req.certified_date
        ))
        conn.commit()
        return {"success": True, "pqr_number": req.pqr_number, "message": f"{req.pqr_number} Onaylı PQR Arşivine Kaydedildi."}
    except (sqlite3.Error, ValueError, TypeError) as e:
        conn.rollback()
        raise_db_http_error(e, "PQR kaydı")
    finally:
        conn.close()

# ---------------------------------------------------------------------------
# Atomik Tescil: pWPS + PQR (proje bazlı, gerekçeli FAIL override)
# ---------------------------------------------------------------------------

@router.post("/register")
def register_pqr(req: RegisterPQRRequest):
    """
    Başarılı PQR testleri onaylandığında pWPS ve PQR'ı tek transaction'da tesciller.

    - Test sonuçlarında FAIL varsa: override_reason zorunludur; kayıt CONDITIONAL olur.
    - pWPS status='REGISTERED', PQR status='REGISTERED'|'CONDITIONAL' olarak arşive girer.
    - Test sonuç raporu (belge) yüklemesi bu adımda zorunlu değildir; ayrı uçtan eklenir.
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

        # Numaralandırma: boş numara verilirse proje koduna göre sunucu üretir.
        # Otomatik numaralar yarış durumunda yeniden üretilir (en fazla 3 deneme);
        # kullanıcı tarafından açıkça verilen çakışan numara 409 döner.
        pwps_req = req.pwps
        pqr_req = req.pqr
        project_code = project["project_code"] if project else None
        auto_pwps_number = not (pwps_req.doc_number or "").strip()
        auto_pqr_number = not (pqr_req.pqr_number or "").strip()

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
                        "position": "Fixed (5G) qualifies Roll (1G); diameter is non-essential in Section 5" if "5G" in pqr_req.position else pqr_req.position,
                    }
                else:
                    # ASME QW-403.9: pWPS'te tek paso > 13 mm ise nitelenen maks. temel metal 1.1T olur.
                    single_pass_over_13mm = any(
                        float(getattr(p, "layer_thickness_mm", 0) or 0) > 13.0
                        for p in (pwps_req.passes or [])
                    )
                    asme_rng = get_asme_test_specimens_and_range(
                        pqr_req.wall_thickness_mm,
                        single_pass_over_13mm=single_pass_over_13mm,
                    )
                    range_snapshot = {
                        "thickness": asme_rng["qualified_thickness_range"]["display"],
                        "diameter": "All Diameters",
                        "base_metal": pqr_req.base_metal_1,
                        "position": "All Positions",
                    }

                status = "CONDITIONAL" if failures else "REGISTERED"

                cursor.execute(
                    """
                    INSERT INTO pqr_records (
                        pqr_number, pwps_id, project_id, standard, manufacturing_type, application_method, category,
                        pipe_od_mm, wall_thickness_mm, base_metal_1, base_metal_2,
                        welding_process, position, progression, filler_metal_data,
                        heat_input_min, heat_input_max, max_interpass_c, min_preheat_c,
                        pwht_applied, pwht_notes, test_results_data, qualified_range_data,
                        backgouged_root, backing_used, joint_type,
                        certified_by, certified_date, status, registration_note
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        pqr_req.certified_by, pqr_req.certified_date, status, registration_note,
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
            "status": status,
            "failures": failures,
            "registration_note": registration_note,
            "document_status": summary["status"],
            "document_checklist": summary,
            "message": (
                f"{pqr_req.pqr_number} ve {pwps_req.doc_number} tescillendi "
                f"({'ŞARTLI' if status == 'CONDITIONAL' else 'Onaylı'}). "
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

# ---------------------------------------------------------------------------
# Atomik Tescil: pWPS + PQR (proje bazlı, gerekçeli FAIL override)
# ---------------------------------------------------------------------------
# PQR Kanıt Belgeleri (Test Sonuç Raporları)
# ---------------------------------------------------------------------------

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
            "SELECT COUNT(*) FROM pqr_documents WHERE pqr_id = ? AND COALESCE(is_deleted,0) = 0",
            (pqr_id,),
        ).fetchone()[0]
        if count >= MAX_FILES_PER_PQR:
            raise HTTPException(status_code=400, detail=f"PQR başına en fazla {MAX_FILES_PER_PQR} aktif belge yüklenebilir.")

        if replaces_document_id is not None:
            prev = conn.execute(
                "SELECT id, is_deleted FROM pqr_documents WHERE id = ? AND pqr_id = ?",
                (replaces_document_id, pqr_id),
            ).fetchone()
            if not prev:
                raise HTTPException(status_code=400, detail="Revizyonu değiştirilecek önceki belge bu PQR'da bulunamadı.")
            if prev["is_deleted"]:
                raise HTTPException(status_code=400, detail="Silinmiş bir belge revizyon kaynağı gösterilemez.")

        content = await file.read()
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
        return FileResponse(
            str(path),
            media_type=doc.get("mime_type") or "application/octet-stream",
            headers={"Content-Disposition": content_disposition(doc.get("file_name", "rapor"), disposition)},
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


# ---------------------------------------------------------------------------
# Arşiv dışa aktarım + eksik rapor takibi (/{pqr_id} rotasından ÖNCE)
# ---------------------------------------------------------------------------

def _filtered_pqr_rows(conn, project_id=None, status=None, doc_status=None,
                      limit: Optional[int] = None, offset: int = 0, q: Optional[str] = None):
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
        like = f"%{q.strip().lower()}%"
        sql += (
            " AND (LOWER(p.pqr_number) LIKE ? OR LOWER(p.base_metal_1) LIKE ?"
            " OR LOWER(COALESCE(p.base_metal_2, '')) LIKE ? OR LOWER(p.standard) LIKE ?"
            " OR LOWER(p.welding_process) LIKE ? OR LOWER(p.position) LIKE ?"
            " OR LOWER(COALESCE(p.certified_by, '')) LIKE ?"
            " OR LOWER(COALESCE(pr.project_code, '')) LIKE ?"
            " OR LOWER(COALESCE(pr.project_name, '')) LIKE ?"
            " OR LOWER(COALESCE(w.doc_number, '')) LIKE ?)"
        )
        params.extend([like] * 10)
    sql += " ORDER BY p.id DESC"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend([limit, max(offset, 0)])
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    doc_types = load_active_doc_types(conn)
    for d in rows:
        summary = build_checklist(d, doc_types.get(int(d["id"]), set()))
        d["doc_status"] = summary["status"]
        d["doc_status_label"] = summary["status_label"]
        d["doc_count"] = summary["doc_count"] if "doc_count" in summary else len(doc_types.get(int(d["id"]), set()))
        d["missing_docs"] = summary["missing"]
        d["missing_docs_labels"] = summary["missing_labels"]
    if doc_status:
        rows = [r for r in rows if r["doc_status"] == doc_status.upper()]
    return rows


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
        columns = [
            ("pqr_number", "PQR No"),
            ("project_code", "Proje Kodu"),
            ("project_name", "Proje Adı"),
            ("pwps_number", "pWPS No"),
            ("standard", "Standart"),
            ("category", "Kategori"),
            ("application_method", "Uygulama Yöntemi"),
            ("manufacturing_type", "İmalat Türü"),
            ("pipe_od_mm", "Çap (OD mm)"),
            ("wall_thickness_mm", "Et Kalınlığı (mm)"),
            ("base_metal_1", "Ana Malzeme"),
            ("welding_process", "Kaynak Prosesi"),
            ("position", "Pozisyon"),
            ("progression", "İlerleme"),
            ("status", "Tescil Durumu"),
            ("doc_status", "Belge Durumu"),
            ("doc_count", "Belge Sayısı"),
            ("missing_docs_labels", "Eksik Belgeler"),
            ("certified_by", "Onaylayan"),
            ("certified_date", "Onay Tarihi"),
            ("created_at", "Kayıt Tarihi"),
        ]
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        if (fmt or "csv").lower() in ("xlsx", "excel"):
            try:
                from openpyxl import Workbook
                from openpyxl.styles import Font
            except ImportError:
                raise HTTPException(status_code=400, detail="Excel dışa aktarım için openpyxl kurulu değil; fmt=csv kullanın.")
            wb = Workbook()
            ws = wb.active
            ws.title = "PQR Arsivi"
            for col_idx, (_, label) in enumerate(columns, start=1):
                cell = ws.cell(row=1, column=col_idx, value=label)
                cell.font = Font(bold=True)
            for row_idx, row in enumerate(rows, start=2):
                for col_idx, (key, _) in enumerate(columns, start=1):
                    value = row.get(key)
                    if isinstance(value, list):
                        value = ", ".join(str(v) for v in value)
                    ws.cell(row=row_idx, column=col_idx, value=value)
            buf = io.BytesIO()
            wb.save(buf)
            return Response(
                content=buf.getvalue(),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename=PQR_Arsiv_{stamp}.xlsx"},
            )
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";")
        writer.writerow([label for _, label in columns])
        for row in rows:
            out = []
            for key, _ in columns:
                value = row.get(key)
                out.append(", ".join(str(v) for v in value) if isinstance(value, list) else value)
            writer.writerow(out)
        csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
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
                    "pwps_number": r.get("pwps_number"),
                    "status": r.get("status"),
                    "doc_status": r.get("doc_status"),
                    "doc_count": r.get("doc_count", 0),
                    "missing_docs": r.get("missing_docs", []),
                    "missing_docs_labels": r.get("missing_docs_labels", []),
                    "certified_date": r.get("certified_date"),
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
):
    """PQR arşiv listesi. Büyük arşivlerde yanıtı sınırlamak için limit/offset
    kullanılır (varsayılan 500, en fazla 2000; geçersiz değerler varsayılana düşer)."""
    try:
        limit_val: Optional[int] = max(1, min(int(limit), 2000)) if limit is not None else 500
    except (TypeError, ValueError):
        limit_val = 500
    try:
        offset_val = max(0, int(offset)) if offset is not None else 0
    except (TypeError, ValueError):
        offset_val = 0
    conn = get_db_connection()
    try:
        rows = _filtered_pqr_rows(
            conn, project_id=project_id, status=status, doc_status=doc_status,
            limit=limit_val, offset=offset_val,
        )
    finally:
        conn.close()
    for d in rows:
        for json_col in ["qualified_range_data", "filler_metal_data", "test_results_data"]:
            if d.get(json_col):
                try:
                    d[json_col] = json.loads(d[json_col])
                except (json.JSONDecodeError, TypeError):
                    pass
        if isinstance(d.get("filler_metal_data"), dict):
            fm = d["filler_metal_data"]
            d["filler_group"] = fm.get("group", fm.get("api_group", 1))
            d["filler_metal_class"] = fm.get("class", fm.get("classification", "E6010"))
        d["doc_status_label"] = d.get("doc_status_label") or None
    return rows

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
    for json_col in ["qualified_range_data", "filler_metal_data", "test_results_data"]:
        if d.get(json_col):
            try:
                d[json_col] = json.loads(d[json_col])
            except (json.JSONDecodeError, TypeError):
                pass
    if isinstance(d.get("filler_metal_data"), dict):
        fm = d["filler_metal_data"]
        d["filler_group"] = fm.get("group", fm.get("api_group", 1))
        d["filler_metal_class"] = fm.get("class", fm.get("classification", "E6010"))
    return d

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
    
    pqr_data = dict(row)
    if pqr_data.get("filler_metal_data"):
        try:
            fm_parsed = json.loads(pqr_data["filler_metal_data"])
            pqr_data["filler_metal_class"] = fm_parsed.get("class") or fm_parsed.get("classification") or "E7018"
            pqr_data["filler_group"] = fm_parsed.get("group") or fm_parsed.get("api_group") or 3
        except (json.JSONDecodeError, TypeError):
            pqr_data["filler_metal_class"] = "E7018"
            pqr_data["filler_group"] = 3

    std = str(pqr_data.get("standard", "API 1104"))

    # Numune yerleşim diyagramı için PQR parametrelerinden plan yeniden üretilir
    # (DB kaydında layout_coordinates saklanmaz).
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
        # Hot-tap fitting tipini manufacturing_type metninden çöz (DB'de ayrı kolon yok)
        _fit = "split_tee"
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

    if std.startswith("API"):
        pdf_bytes = generate_api1104_pqr_pdf(pqr_data)
    else:
        pdf_bytes = generate_asme_qw483_pqr_pdf(pqr_data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(f"{pqr_data.get('pqr_number', 'PQR')}.pdf")}
    )
