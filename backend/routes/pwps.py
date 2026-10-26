"""
pWPS Router - Module 1
Generates intelligent pass sequences, consumable suggestions, boundary enforcement,
dynamic heat input, and PQR destructive specimen forecast.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Optional, Dict, Any, Tuple
import json
import sqlite3
from backend.validation import SizeLimitedModel

# Import domain schemas, models, and pass generation engine from backend.engines.pwps
from backend.engines.pwps import (
    PassParam,
    GeneratePassesRequest,
    RecalculatePassRequest,
    SavePWPSRequest,
    ThermalRecommendationRequest,
    get_filler_by_classification,
    find_strategy_by_id_or_alias,
    is_strategy_compatible,
    resolve_consumable_strategy,
    resolve_electrode_for_pass,
    build_pass_param,
    LAYER_TARGET_BY_PROCESS,
    LAYER_MAX_BY_PROCESS,
    _layer_target_mm,
    _groove_width_at_height,
    _max_bead_width_mm,
    compute_pass_layer_thicknesses,
    _resolve_pass_types_and_thicknesses,
    _apply_hot_tap_split_model,
    _apply_split_pass_model,
    _apply_repair_weld_model,
    _pass_display_name,
    _append_construction_notices,
    _expand_beads,
    _forecast_pqr_specimens,
    _evaluate_inservice_burn_through,
    generate_pwps_passes_logic
)
from backend.engines.thermal_engine import get_complete_thermal_package
from backend.engines.heat_input import calculate_arc_energy, PROCESS_EFFICIENCY
from backend.database.seed_data import FILLER_METALS
from backend.database.db import get_db_connection, raise_db_http_error

router = APIRouter(prefix="/api/pwps", tags=["pWPS"])


@router.post("/recalculate-pass")
def recalculate_pass(req: RecalculatePassRequest):
    """
    Recalculates an individual pass when the user toggles progression (uphill/downhill)
    or modifies brand, electrode model, or diameter in the pass table.
    """
    p_type = req.pass_type or "fill"
    p_name_low = req.pass_name.lower()
    if "kök" in p_name_low or "root" in p_name_low:
        p_type = "root"
    elif "sıcak" in p_name_low or "hot" in p_name_low:
        p_type = "hot"
    elif "kapak" in p_name_low or "cap" in p_name_low:
        p_type = "cap"
    elif "temper" in p_name_low:
        p_type = "temper_bead"

    electrode = resolve_electrode_for_pass(
        base_metal=req.base_metal,
        pass_type=p_type,
        progression=req.progression,
        welding_process=req.welding_process,
        category=req.category,
        wall_thickness_mm=req.wall_thickness_mm,
        custom_filler=req.custom_filler
    )
    param = build_pass_param(
        pass_number=req.pass_number,
        pass_name=req.pass_name,
        pass_type=p_type,
        classification=electrode,
        wall_thickness_mm=req.wall_thickness_mm,
        selected_brand=req.selected_brand,
        default_process=req.welding_process,
        forced_progression=req.progression,
        forced_diameter_mm=req.diameter_mm,
        layer_thickness_mm=req.layer_thickness_mm
    )
    return param.model_dump()


@router.post("/generate-passes")
def generate_passes(req: GeneratePassesRequest):
    """
    Generates intelligent pass layers, consumable selections, manufacturer operating parameters,
    dynamic heat input, and PQR destructive specimen forecast.
    """
    if req.wall_thickness_mm <= 0:
        raise HTTPException(status_code=400, detail="Et kalınlığı (wall_thickness_mm) 0'dan büyük olmalıdır.")
    if req.product_form == "plate" and req.standard.startswith("API"):
        raise HTTPException(
            status_code=400,
            detail="API 1104 standardı plaka kaynağını kapsamaz (yalnızca boru ve boru hattı bağlantıları). Lütfen standardı ASME Section IX olarak seçiniz."
        )
    if req.product_form == "pipe" and req.pipe_od_mm is not None and req.pipe_od_mm <= 0:
        raise HTTPException(status_code=400, detail="Boru dış çapı (pipe_od_mm) 0'dan büyük olmalıdır.")

    # API 1104 Section 10 (Repair) doğrulaması
    if req.manufacturing_type == "repair_weld" and not str(req.standard or "").startswith("ASME"):
        _valid_rt = {"full_thickness", "internal_partial", "external_partial", "cover_pass", "back_weld"}
        if (req.repair_type or "full_thickness") not in _valid_rt:
            raise HTTPException(
                status_code=400,
                detail=("Geçersiz tamir tipi (repair_type). Geçerli değerler: "
                        "full_thickness, internal_partial, external_partial, cover_pass, back_weld (API 1104 Table 11).")
            )

    return generate_pwps_passes_logic(req)


@router.post("/thermal-recommendations")
def get_thermal_recommendations_endpoint(req: ThermalRecommendationRequest):
    """
    Computes real-time thermal and metallurgical recommendations based on chemistry, thickness, ambient air temp, and electrode type.
    """
    return get_complete_thermal_package(
        standard=req.standard,
        base_metal=req.base_metal,
        wall_thickness_mm=req.wall_thickness_mm,
        ambient_temp_c=req.ambient_temp_c,
        is_cellulosic=req.is_cellulosic,
        category=req.category,
        mtc_ce=req.mtc_ce,
        mtc_pcm=req.mtc_pcm,
        heat_input_kj_mm=req.heat_input_kj_mm,
        chemistry=req.chemistry,
        d2_mm=req.d2_mm or 0.0,
        d3_mm=req.d3_mm or 0.0,
        hydrogen_class=req.hydrogen_class or "H10",
        process=req.welding_process or "SMAW",
        used_pipe=bool(req.used_pipe),
        sour_service=bool(req.sour_service),
        weld_chemistry=req.weld_chemistry,
        weld_length_mm=req.weld_length_mm,
        is_multi_pass=req.is_multi_pass,
        postheat_applied=req.postheat_applied,
    )


@router.post("/validate-param")
def validate_param(
    classification: str,
    diameter_mm: float,
    amperage: float,
    voltage: float,
    travel_speed_mm_min: float,
    welding_process: str = "SMAW",
    layer_thickness_mm: Optional[float] = None,
    standard: Optional[str] = None,
    coupon_thickness_mm: Optional[float] = None,
    max_layer_thickness_mm: Optional[float] = None,
    min_layer_thickness_mm: Optional[float] = None
):
    """
    Boundary enforcement: Checks against manufacturer catalog limits.
    ASME Section IX QW-403.9: tek paso > 13 mm bir İHLAL DEĞİLDİR; nitelenen maks.
    temel metal kalınlığı 1.1T ile sınırlanır (uyarı olarak raporlanır).
    """
    if travel_speed_mm_min <= 0:
        raise HTTPException(status_code=400, detail="İlerleme hızı (travel_speed_mm_min) 0'dan büyük olmalıdır.")

    matched_size = None
    for f in FILLER_METALS:
        if isinstance(f, dict) and f.get("classification") == classification:
            sizes = f.get("sizes")
            if isinstance(sizes, list):
                for s in sizes:
                    if isinstance(s, dict) and abs(float(s.get("diameter_mm", 0.0)) - diameter_mm) < 0.2:
                        matched_size = s
                        break
            break

    errors = []
    warnings = []
    if matched_size:
        if amperage < matched_size["min_amps"] or amperage > matched_size["max_amps"]:
            errors.append(f"Akım ({amperage} A) üretici güvenli sınırları ({matched_size['min_amps']} - {matched_size['max_amps']} A) dışındadır!")
        if voltage < matched_size["min_volts"] or voltage > matched_size["max_volts"]:
            errors.append(f"Gerilim ({voltage} V) üretici güvenli sınırları ({matched_size['min_volts']} - {matched_size['max_volts']} V) dışındadır!")

    # ASME Section IX QW-403.9 — kısıt (ihlal değil)
    qw403_9 = None
    is_asme = bool(standard and standard.upper().startswith("ASME"))
    if is_asme and layer_thickness_mm is not None and layer_thickness_mm > 13.0:
        cap_11t = None
        if coupon_thickness_mm is not None and coupon_thickness_mm > 0:
            cap_11t = round(1.1 * float(coupon_thickness_mm), 2)
        cap_txt = f"1.1T = {cap_11t} mm" if cap_11t is not None else "1.1T (T: kalifiye kupon kalınlığı)"
        warnings.append(
            f"ASME QW-403.9 Kısıtı (İhlal Değil): Tek paso kalınlığı ({layer_thickness_mm} mm) > 13.0 mm (1/2 in.) olduğundan "
            f"nitelenen maksimum temel metal kalınlığı 2T yerine {cap_txt} ile sınırlandırılır (QW-451.1 Not 3)."
        )
        qw403_9 = {
            "single_pass_over_13mm": True,
            "qualified_max_base_metal_mm": cap_11t,
            "rule": "ASME QW-403.9 / QW-451.1 Not 3",
        }
    elif layer_thickness_mm is not None and layer_thickness_mm <= 13.0 and is_asme:
        qw403_9 = {"single_pass_over_13mm": False, "qualified_max_base_metal_mm": None, "rule": "ASME QW-403.9 / QW-451.1 Not 3"}

    # Katman kalınlığı sınır kontrolü (süreç tabanlı + proje)
    layer_limits = None
    if layer_thickness_mm is not None:
        proc_lt = (welding_process or "SMAW").upper()
        proc_target = LAYER_TARGET_BY_PROCESS.get(proc_lt, 2.2)
        proc_max = LAYER_MAX_BY_PROCESS.get(proc_lt, 3.5)
        eff_max = max_layer_thickness_mm if (max_layer_thickness_mm and max_layer_thickness_mm > 0) else proc_max
        layer_limits = {
            "process": proc_lt,
            "target_mm": proc_target,
            "process_max_mm": proc_max,
            "effective_max_mm": eff_max,
        }
        enforce_layer = bool(max_layer_thickness_mm and max_layer_thickness_mm > 0) or is_asme
        if enforce_layer and layer_thickness_mm > eff_max:
            warnings.append(
                f"Katman kalınlığı ({layer_thickness_mm} mm), {proc_lt} için etkin maksimumu "
                f"({eff_max} mm) aşıyor. Katman daha ince pasolara bölünmelidir (Split-Pass). "
                f"(Tarama değeri; proje WPS/şartnamesine göre teyit edilmelidir.)"
            )
        if min_layer_thickness_mm is not None and min_layer_thickness_mm > 0 and layer_thickness_mm < min_layer_thickness_mm:
            warnings.append(
                f"Katman kalınlığı ({layer_thickness_mm} mm), belirtilen minimumun "
                f"({min_layer_thickness_mm} mm) altındadır."
            )

    arc_e = calculate_arc_energy(voltage, amperage, travel_speed_mm_min)
    proc_key = welding_process.upper() if welding_process else "SMAW"
    k_val = float(PROCESS_EFFICIENCY.get(proc_key, 0.80))
    net_hi = round(k_val * arc_e, 3)

    hi_nom = round(arc_e, 2)
    hi_min = round(arc_e * 0.80, 2)
    hi_max = round(arc_e * 1.20, 2)

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "qw403_9": qw403_9,
        "layer_limits": layer_limits,
        "heat_input_kj_mm": hi_nom,
        "min_heat_input_kj_mm": hi_min,
        "max_heat_input_kj_mm": hi_max,
        "heat_input_range": f"{hi_min:.2f} - {hi_max:.2f} kJ/mm",
        "arc_energy_kj_mm": arc_e,
        "net_heat_input_kj_mm": net_hi,
        "thermal_efficiency_k": k_val,
        "catalog_limits": matched_size,
        "api1104_essential_variable": True,
        "api1104_rule": "API 1104 22. Baskı Tablo 1 (5.4.2.8.c) & Tablo 20 (12.5.2.9.c): ±%20 Isı Girdisi Essential Variable'dır."
    }


def _build_layer_settings(req: SavePWPSRequest) -> Optional[str]:
    """Katman/çoklu-paso eşiklerini JSON olarak serileştirir (yoksa None)."""
    data = {
        k: v for k, v in {
            "bead_dia_factor": req.bead_dia_factor,
            "max_bead_width_mm": req.max_bead_width_mm,
            "min_bead_width_mm": req.min_bead_width_mm,
            "target_layer_thickness_mm": req.target_layer_thickness_mm,
            "max_layer_thickness_mm": req.max_layer_thickness_mm,
        }.items() if v is not None
    }
    return json.dumps(data) if data else None


@router.post("/save")
def save_pwps(req: SavePWPSRequest):
    conn = get_db_connection()
    cursor = conn.cursor()
    layer_settings_json = _build_layer_settings(req)
    try:
        cursor.execute("""
        INSERT INTO pwps_records (
            doc_number, standard, manufacturing_type, application_method, category,
            pipe_nps, pipe_od_mm, pipe_od_in, wall_thickness_mm, wall_thickness_in,
            base_metal_1, base_metal_2, joint_type, bevel_angle, root_face_mm, root_gap_mm,
            welding_process, position, progression, passes_data, author, project_id, status,
            layer_settings, hot_tap_fitting, hot_tap_view, fitting_thickness_mm
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            project_id=COALESCE(excluded.project_id, pwps_records.project_id),
            layer_settings=excluded.layer_settings,
            hot_tap_fitting=excluded.hot_tap_fitting,
            hot_tap_view=excluded.hot_tap_view,
            fitting_thickness_mm=excluded.fitting_thickness_mm
        """, (
            req.doc_number, req.standard, req.manufacturing_type, req.application_method, req.category,
            req.pipe_nps, req.pipe_od_mm, req.pipe_od_in, req.wall_thickness_mm, req.wall_thickness_in,
            req.base_metal_1, req.base_metal_2, req.joint_type, req.bevel_angle, req.root_face_mm, req.root_gap_mm,
            req.welding_process, req.position, req.progression, json.dumps([p.model_dump() for p in req.passes]),
            req.author, req.project_id, (req.status or "DRAFT"), layer_settings_json,
            req.hot_tap_fitting, req.hot_tap_view, req.fitting_thickness_mm
        ))
        conn.commit()
        return {"success": True, "message": f"{req.doc_number} başarıyla kaydedildi."}
    except (sqlite3.Error, ValueError, TypeError) as e:
        conn.rollback()
        raise_db_http_error(e, "pWPS kaydı")
    finally:
        conn.close()


@router.get("/list")
def list_pwps(project_id: Optional[int] = None, status: Optional[str] = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    sql = """
        SELECT w.id, w.doc_number, w.standard, w.application_method, w.pipe_od_mm, w.wall_thickness_mm,
               w.base_metal_1, w.welding_process, w.created_at, w.status, w.project_id,
               p.project_code AS project_code, p.project_name AS project_name
        FROM pwps_records w
        LEFT JOIN projects p ON p.id = w.project_id
        WHERE 1=1
    """
    params: List[Any] = []
    if project_id is not None:
        sql += " AND w.project_id = ?"
        params.append(project_id)
    if status:
        sql += " AND w.status = ?"
        params.append(status.upper())
    sql += " ORDER BY w.id DESC"
    cursor.execute(sql, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


@router.get("/{pwps_id}")
def get_pwps(pwps_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT w.*, p.project_code AS project_code, p.project_name AS project_name
        FROM pwps_records w
        LEFT JOIN projects p ON p.id = w.project_id
        WHERE w.id = ?
        """,
        (pwps_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="pWPS kaydı bulunamadı.")
    d = dict(row)
    if d.get("passes_data"):
        try:
            d["passes"] = json.loads(d["passes_data"])
        except (json.JSONDecodeError, TypeError):
            d["passes"] = []
    if d.get("layer_settings"):
        try:
            d["layer_settings"] = json.loads(d["layer_settings"])
        except (json.JSONDecodeError, TypeError):
            d["layer_settings"] = {}
    else:
        d["layer_settings"] = {}
    return d
