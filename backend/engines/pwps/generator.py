"""
pWPS Core Generator Engine - Assembles the full passes sequence, forecast, and metallurgical package.
"""

from typing import List, Optional, Dict, Any, Tuple
from backend.engines.pwps.schemas import PassParam, GeneratePassesRequest
from backend.engines.pwps.consumables import (
    resolve_consumable_strategy,
    resolve_electrode_for_pass,
    build_pass_param
)
from backend.engines.pwps.geometry import _resolve_pass_types_and_thicknesses
from backend.engines.pwps.models import (
    _pass_display_name,
    _apply_split_pass_model,
    _apply_repair_weld_model,
    _forecast_pqr_specimens,
    _append_construction_notices,
    _evaluate_inservice_burn_through,
    _expand_beads
)
from backend.engines.thermal_engine import get_complete_thermal_package


def generate_pwps_passes_logic(req: GeneratePassesRequest) -> Dict[str, Any]:
    """
    Executes the comprehensive pass sequencing, consumable assignment,
    joint geometry modeling, PQR specimen forecasting, and thermal recommendations.
    """
    t = float(req.wall_thickness_mm)
    passes: List[PassParam] = []
    brand = req.selected_brand or "Lincoln Electric"

    # Resolve active consumable strategy
    strategy, notices = resolve_consumable_strategy(req)

    def get_pass_overrides(pass_idx: int, pass_type: str, pass_name: str = "") -> Tuple[str, str, Optional[float], Optional[str]]:
        keys = [str(pass_idx), str(pass_idx - 1), pass_type.lower(), pass_name.lower()]

        prog: Optional[str] = None
        if req.pass_progressions:
            for k, v in req.pass_progressions.items():
                if k.lower() in keys or k == str(pass_idx):
                    prog = v
                    break
        if not prog and strategy.get("id") in ("pipeline_hybrid", "api_pipeline_hybrid"):
            prog = "vertical_down" if pass_type == "root" else "vertical_up"
        if not prog and (req.consumable_strategy or "auto") != "auto":
            s_prog = strategy.get("progression")
            if s_prog in ("vertical_up", "vertical_down"):
                prog = s_prog
            elif s_prog == "hybrid":
                prog = "vertical_down" if pass_type == "root" else "vertical_up"
        prog = prog or req.progression or "vertical_down"

        p_brand: Optional[str] = None
        if req.pass_brands:
            for k, v in req.pass_brands.items():
                if k.lower() in keys or k == str(pass_idx):
                    p_brand = v
                    break
        p_brand = p_brand or brand

        p_dia: Optional[float] = None
        if req.pass_diameters:
            for k, v_dia in req.pass_diameters.items():
                if k.lower() in keys or k == str(pass_idx):
                    p_dia = float(v_dia)
                    break

        custom_f: Optional[str] = None
        if req.pass_fillers:
            for k, v_fill in req.pass_fillers.items():
                if k.lower() in keys or k == str(pass_idx):
                    custom_f = v_fill
                    break
        if not custom_f and req.custom_fillers:
            custom_f = req.custom_fillers.get(pass_type)

        return prog, p_brand, p_dia, custom_f

    is_hot_tap = (req.manufacturing_type == "hot_tap" or req.category == "Annex B")
    hot_tap_fitting = (req.hot_tap_fitting or "split_tee").lower()
    tf = float(req.fitting_thickness_mm or 9.5)
    th = float(req.wall_thickness_mm)
    branch_b = float(req.branch_thickness_mm or req.fitting_thickness_mm or 9.5)
    t_branch_groove = min(branch_b, 9.5)

    _allowed_views = {
        "split_tee": ["fillet", "longitudinal"],
        "full_encirclement_sleeve": ["fillet", "longitudinal", "branch", "sb_fillet"],
        "reinforcement_pad": ["fillet", "longitudinal", "branch"],
        "saddle": ["fillet", "longitudinal", "branch"],
        "reinforcing_sleeve": ["longitudinal", "branch", "fillet"],
    }
    _raw_view = (req.hot_tap_view or "fillet").lower()
    hot_tap_view = _raw_view if _raw_view in _allowed_views.get(hot_tap_fitting, ["fillet", "longitudinal"]) else "fillet"

    pass_types, thicknesses = _resolve_pass_types_and_thicknesses(
        req, strategy, is_hot_tap, hot_tap_view, hot_tap_fitting, t, th, tf, branch_b, t_branch_groove
    )

    fill_idx = 1
    for idx, p_type in enumerate(pass_types):
        pass_num = idx + 1
        p_name, fill_idx = _pass_display_name(p_type, is_hot_tap, hot_tap_view, hot_tap_fitting, fill_idx)
        if is_hot_tap and hot_tap_view == "longitudinal":
            effective_weld_t = tf
        elif is_hot_tap and hot_tap_view == "branch":
            effective_weld_t = round(0.707 * max(3.0 * branch_b / 8.0, 6.35), 2)
        elif is_hot_tap and hot_tap_view == "sb_fillet":
            effective_weld_t = t_branch_groove
        else:
            effective_weld_t = t
        p_prog, p_brand, p_dia, custom_p = get_pass_overrides(pass_num, p_type, p_name)
        p_class = resolve_electrode_for_pass(
            base_metal=req.base_metal_1,
            pass_type=p_type,
            progression=p_prog,
            welding_process=req.welding_process,
            category=req.category,
            wall_thickness_mm=effective_weld_t,
            custom_filler=custom_p or (strategy.get(p_type) if req.consumable_strategy and req.consumable_strategy != "auto" else None)
        )
        param = build_pass_param(
            pass_number=pass_num,
            pass_name=p_name,
            pass_type=p_type,
            classification=p_class,
            wall_thickness_mm=effective_weld_t,
            selected_brand=p_brand,
            default_process=req.welding_process,
            forced_progression=p_prog,
            forced_diameter_mm=p_dia,
            layer_thickness_mm=thicknesses[idx] if idx < len(thicknesses) else None
        )
        passes.append(param)

    if req.pass_overrides:
        for po in req.pass_overrides:
            p_idx = po.get("pass_number")
            p_name = po.get("pass_name", "")
            for p in passes:
                if (p_idx is not None and p.pass_number == p_idx) or (p_name and p_name.lower() in p.pass_name.lower()):
                    if "layer_thickness_mm" in po and po["layer_thickness_mm"] is not None:
                        p.layer_thickness_mm = float(po["layer_thickness_mm"])

    _apply_split_pass_model(req, passes, notices)

    passes = _apply_repair_weld_model(req, passes, notices)

    forecast, active_proc, single_pass_over_13mm = _forecast_pqr_specimens(
        req, passes, is_hot_tap, hot_tap_view, notices
    )
    _append_construction_notices(req, passes, strategy, notices, is_hot_tap, hot_tap_view, single_pass_over_13mm, tf, th)
    burn_through_eval = _evaluate_inservice_burn_through(req, passes, is_hot_tap, hot_tap_view, tf)
    if req.expand_beads:
        passes = _expand_beads(passes)

    # Dynamic thermal & metallurgical engineering recommendations
    is_cell = False
    if passes:
        p0_fm = passes[0].filler_metal.upper()
        is_cell = any(x in p0_fm for x in ["E6010", "E7010", "E8010"]) or (getattr(passes[0], "is_low_hydrogen", None) is False)

    thermal_pkg = get_complete_thermal_package(
        standard=req.standard,
        base_metal=req.base_metal_1,
        wall_thickness_mm=req.wall_thickness_mm,
        ambient_temp_c=req.ambient_temp_c if req.ambient_temp_c is not None else 20.0,
        is_cellulosic=is_cell,
        category=req.category,
        mtc_ce=req.mtc_ce,
        mtc_pcm=req.mtc_pcm,
        heat_input_kj_mm=(passes[0].heat_input_kj_mm if passes else None),
        chemistry=req.mtc_chemistry,
        process=active_proc,
        used_pipe=bool(req.used_pipe),
        sour_service=(
            req.sour_service
            if req.sour_service is not None
            else any(k in str(req.service_condition or "").lower() for k in ("sour", "nace", "eksi"))
        ),
        is_multi_pass=len(passes) > 1,
    )

    return {
        "passes": [p.model_dump() for p in passes],
        "total_passes": len(passes),
        "active_strategy": strategy,
        "selected_brand": brand,
        "notices": notices,
        "pqr_forecast": forecast,
        "burn_through_risk": burn_through_eval,
        "thermal_recommendations": thermal_pkg
    }
