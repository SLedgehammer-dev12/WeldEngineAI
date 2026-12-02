"""
PQR Specimen Planning Engine - Resolves required destructive test specimens, qualified thickness & diameter ranges,
and 2D/3D cutting quadrant coordinates per API 1104 and ASME Section IX.
"""

import re
from typing import Dict, Any, Optional
from backend.engines.pqr.schemas import SpecimenPlanRequest
from backend.engines.pqr.fit_check import compute_fit_check
from backend.database.seed_data import API5L_MATERIALS
from backend.engines.api1104_engine import (
    get_api1104_test_specimens, 
    get_api1104_qualified_thickness_range, 
    get_api1104_qualified_diameter_range
)
from backend.engines.asme_engine import (
    get_asme_test_specimens_and_range,
    generate_asme_specimen_locations
)
from backend.engines.iso15614_engine import (
    get_iso15614_test_specimens_and_range,
    evaluate_iso15608_group
)


def is_fillet_joint(position: Optional[str] = None, joint_type: Optional[str] = None) -> bool:
    """Pozisyon (1F–6F) veya birleştirme tipinden (Fillet / Köşe) köşe kaynağı olup olmadığını belirler."""
    pos = str(position or "").upper()
    jt = str(joint_type or "").lower()
    return bool(re.search(r"[1-6]F\b", pos)) or ("fillet" in jt) or ("köşe" in jt)


def compute_specimen_plan_logic(req: SpecimenPlanRequest) -> Dict[str, Any]:
    """
    Computes required destructive test specimens, qualified ranges, and 3D clock quadrant coordinates.
    """
    is_fillet = is_fillet_joint(getattr(req, "position", None), getattr(req, "joint_type", None))
    is_iso = "ISO" in req.standard or "15614" in req.standard
    if is_iso:
        iso_level = 1 if ("Level 1" in req.standard or "Seviye 1" in req.standard) else 2
        iso_grp = evaluate_iso15608_group(req.base_metal_1)["iso15608_group"]
        if req.category in ["Category II", "Toughness Required", "Impact Tested"]:
            req_impact = True
        elif req.category in ["Category I", "Exempt"]:
            req_impact = False
        else:
            req_impact = None

        plan = get_iso15614_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            pipe_od_mm=req.pipe_od_mm if req.product_form != "plate" else None,
            product_form=req.product_form or "pipe",
            level=iso_level,
            material_group=iso_grp,
            impact_testing_required=req_impact,
            is_fillet=is_fillet,
        )
        t_range = {
            "min_mm": plan["qualified_thickness_range"]["min_mm"],
            "max_mm": plan["qualified_thickness_range"]["max_mm"],
            "display_range": plan["qualified_thickness_range"]["display"],
            "rule_basis": plan["qualified_thickness_range"]["rule_basis"]
        }
        d_range = {
            "min_mm": plan["qualified_diameter_range"]["min_mm"],
            "max_mm": plan["qualified_diameter_range"]["max_mm"],
            "display_range": plan["qualified_diameter_range"]["display"],
            "rule_basis": plan["qualified_diameter_range"]["rule_basis"]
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

    smys_val = 42.0
    for mat in API5L_MATERIALS:
        if isinstance(mat, dict) and mat.get("grade") == req.base_metal_1:
            smys_val = float(str(mat.get("smys_ksi") or 42.0))
            break

    if req.product_form == "plate":
        if req.standard.startswith("API"):
            raise ValueError(
                "API 1104 standardı plaka kaynağını kapsamaz (yalnızca boru ve boru bağlantıları). Lütfen standardı ASME Section IX veya EN ISO 15614-1 olarak seçiniz."
            )
        req_impact = (req.category in ["Category II", "Toughness Required"])
        plan = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            impact_testing_required=req_impact,
            product_form="plate",
            side_bend_substitution=bool(req.side_bend_substitution),
            welding_process=req.welding_process or "SMAW",
            is_fillet=is_fillet,
        )
        plan["product_form"] = "plate"
        plan["layout_coordinates"] = generate_asme_specimen_locations(
            coupon_thickness_T_mm=req.wall_thickness_mm,
            pipe_od_mm=req.pipe_od_mm,
            product_form="plate",
            impact_testing_required=req_impact,
            side_bend_substitution=bool(req.side_bend_substitution),
            is_fillet=is_fillet,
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
            repair_type=req.repair_type or "full_thickness",
            is_fillet=is_fillet and not is_annex_b,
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
            welding_process=req.welding_process or "SMAW",
            is_fillet=is_fillet,
        )
        product_form = getattr(req, "product_form", "pipe") or "pipe"
        plan["product_form"] = product_form
        plan["layout_coordinates"] = generate_asme_specimen_locations(
            coupon_thickness_T_mm=req.wall_thickness_mm,
            pipe_od_mm=req.pipe_od_mm,
            product_form=product_form,
            impact_testing_required=req_impact,
            side_bend_substitution=bool(req.side_bend_substitution),
            is_fillet=is_fillet,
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
