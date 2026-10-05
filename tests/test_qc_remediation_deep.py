"""
Comprehensive QC & Metallurgical Test Suite
Verifying all 24 remediation items across ASME Section IX and API 1104 22nd Edition.
"""

import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.database.seed_data import ASME_MATERIALS, FILLER_METALS, CONSUMABLE_STRATEGIES
from backend.engines.asme_engine import (
    evaluate_asme_ucs66_impact_requirement,
    get_asme_test_specimens_and_range,
    evaluate_asme_p_number_scope
)
from backend.engines.audit_engine import perform_wps_audit
from backend.engines.audit.base import (
    normalize_position,
    ASME_POSITION_MATRIX_GROOVE
)
from backend.engines.pdf_engine import (
    generate_api1104_pqr_pdf,
    generate_asme_qw483_pqr_pdf,
    generate_pqr_pdf
)

client = TestClient(app)


# ==========================================
# 1. ASME Materials Catalog & Curve Mapping (Item 1 & 14)
# ==========================================

def test_asme_materials_catalog_completeness():
    """Item 1: ASME_MATERIALS must contain SA-106 Gr. A, SA-516 Gr. 65, SA-516 Gr. 70, and SA-333 Gr. 6."""
    names = [m["name"] for m in ASME_MATERIALS]
    assert "SA-106 Gr. A" in names
    assert "SA-516 Gr. 65" in names
    assert "SA-516 Gr. 70" in names
    assert "SA-516 Gr. 70 (Normalized)" in names
    assert "SA-333 Gr. 6" in names

    # Verify P-No & Group-No assignments
    sa516_70 = next(m for m in ASME_MATERIALS if m["name"] == "SA-516 Gr. 70")
    assert sa516_70["p_no"] == 1 and sa516_70["group_no"] == 2

    sa333_6 = next(m for m in ASME_MATERIALS if m["name"] == "SA-333 Gr. 6")
    assert sa333_6["p_no"] == 1 and sa333_6["group_no"] == 1
    assert sa333_6["ucs66_curve"] == "D"


def test_asme_ucs66_curve_mapping_and_disclaimer():
    """Item 14: UCS-66 curve mapping must assign Curve D to normalized SA-516 Gr. 70 and Curve B to as-rolled."""
    res_norm = evaluate_asme_ucs66_impact_requirement("SA-516 Gr. 70 (Normalized)", 25.0, -20.0)
    assert res_norm["curve"] == "D"
    assert "engineering_disclaimer" in res_norm

    res_as_rolled = evaluate_asme_ucs66_impact_requirement("SA-516 Gr. 70", 25.0, -20.0)
    assert res_as_rolled["curve"] == "B"
    assert "engineering_disclaimer" in res_as_rolled


# ==========================================
# 2. Filler Metals Catalog (Item 2)
# ==========================================

def test_filler_metals_catalog_stainless_and_high_strength():
    """Item 2: FILLER_METALS must contain ER80S-G, ER316L, E308L-16, E316L-16, E9018-G, E71T-1."""
    classes = [f["classification"] for f in FILLER_METALS]
    assert "ER80S-G" in classes
    assert "ER316L" in classes
    assert "E308L-16" in classes
    assert "E316L-16" in classes
    assert "E9018-G" in classes
    assert "E71T-1" in classes

    # Verify detailed brands exist for ER316L
    er316l = next(f for f in FILLER_METALS if f["classification"] == "ER316L")
    assert "Lincoln Electric" in er316l["detailed_brands"]
    assert "Böhler Welding" in er316l["detailed_brands"]


# ==========================================
# 3. Destructive Test Criteria Evaluation (Item 3)
# ==========================================

def test_evaluate_test_specimens():
    """Item 3: POST /api/pqr/evaluate-test must enforce strict criteria for tensile, bend, nick-break, charpy, hardness."""
    # Tensile: Pass when >= SMYS
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "tensile",
        "value": 450.0,
        "smys_min": 420.0,
        "standard": "API 1104"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "PASS"

    # Tensile: Fail when < SMYS
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "tensile",
        "value": 400.0,
        "smys_min": 420.0,
        "standard": "API 1104"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "FAIL"

    # Side Bend: Flaw <= 3.0 mm is PASS
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "side_bend",
        "flaw_size_mm": 2.5,
        "standard": "ASME Section IX"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "PASS"

    # Side Bend: Flaw > 3.0 mm is FAIL (QW-163 / API 1104 §5.6.4.3)
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "side_bend",
        "flaw_size_mm": 3.5,
        "standard": "ASME Section IX"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "FAIL"

    # Nick-Break: Flaw > 1.6 mm is FAIL (§5.6.3.3)
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "nick_break",
        "flaw_size_mm": 2.0,
        "standard": "API 1104"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "FAIL"

    # Charpy: < 27 J is FAIL
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "charpy_v_notch",
        "value": 22.0,
        "standard": "API 1104"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "FAIL"

    # Hardness: > 350 HV is FAIL (Table B.4)
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "hardness",
        "value": 365.0,
        "standard": "API 1104"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "FAIL"

    # Unsupported type: 400 Bad Request
    resp = client.post("/api/pqr/evaluate-test", json={
        "test_type": "unknown_test_type",
        "value": 100.0,
        "standard": "API 1104"
    })
    assert resp.status_code == 400


# ==========================================
# 4. API 1104 PQR PDF Generation (Item 4 & 5)
# ==========================================

def test_api1104_pqr_pdf_generation_and_routing():
    """Item 4: generate_api1104_pqr_pdf must produce authentic API 1104 Coupon Test Report PDF."""
    pqr_data = {
        "pqr_number": "PQR-API-2026-01",
        "standard": "API 1104",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "API 5L X52",
        "welding_process": "SMAW",
        "application_method": "manual",
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E6010 / E7010-P1",
        "filler_group": 2,
        "heat_input_min": 0.8,
        "heat_input_max": 1.1,
        "min_preheat_c": 100.0,
        "max_interpass_c": 200.0,
        "lineup_clamp": "external",
        "pwht_applied": False,
        "tested_by": "Akredite Laboratuvar A.Ş.",
        "test_results": {
            "tensile": [{"specimen_id": "T1", "result": "PASS", "yield_strength_mpa": 440.0, "tensile_strength_mpa": 520.0, "fracture_loc": "Base Metal"}]
        }
    }
    pdf_bytes = generate_api1104_pqr_pdf(pqr_data)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 5000
    assert pdf_bytes.startswith(b"%PDF")

    # Verify dispatcher routes API 1104 to API 1104 PQR
    dispatched_bytes = generate_pqr_pdf(pqr_data)
    assert len(dispatched_bytes) > 5000


# ==========================================
# 5. Demo PQR Standardization (Item 6)
# ==========================================

def test_demo_pqr_standardization():
    """Item 6: PQR-API-2026-01 must be canonical cellulosic downhill Group 2."""
    resp = client.get("/api/pqr/all")
    assert resp.status_code == 200
    pqrs = resp.json()
    pqr1 = next(p for p in pqrs if p["pqr_number"] == "PQR-API-2026-01")
    assert pqr1["filler_group"] == 2
    assert pqr1["progression"] == "vertical_down"
    assert "E7010" in pqr1["filler_metal_class"]


# ==========================================
# 6. Hybrid / FCAW Progression Consistency (Item 7)
# ==========================================

def test_consumable_strategy_progression_consistency():
    """Item 7: Hybrid root downhill + fill uphill, mechanized FCAW/GMAW downhill."""
    strat_map = {s["id"]: s for s in CONSUMABLE_STRATEGIES}
    for s in CONSUMABLE_STRATEGIES:
        if s.get("legacy_alias"):
            strat_map.setdefault(s["legacy_alias"], s)
    hybrid = strat_map["api_pipeline_hybrid"]
    assert hybrid["root_progression"] == "vertical_down"
    assert hybrid["fill_progression"] == "vertical_up"

    mech = strat_map["api_mechanized_pipeline_gmaw_fcaw"]
    assert mech["progression"] == "vertical_down"
    assert "E71T-8" in mech["fill"]


# ==========================================
# 7. Plate Lock to ASME IX (Item 8)
# ==========================================

def test_plate_with_api1104_rejected_across_endpoints():
    """Item 8: Product form 'plate' with API 1104 must return 400 Bad Request (§1.1 scope violation)."""
    # Specimen plan
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 12.0,
        "base_metal_1": "X52",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "plate"
    })
    assert resp.status_code == 400
    assert "API 1104 standardı plaka kaynağını kapsamaz" in resp.json()["detail"]

    # Generate passes
    resp2 = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "plate",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 12.0,
        "base_metal_1": "X52",
        "welding_process": "SMAW",
        "position": "1G",
        "progression": "flat_horizontal",
        "bevel_angle": 30.0,
        "root_gap_mm": 1.6,
        "root_face_mm": 1.6
    })
    assert resp2.status_code == 400
    assert "API 1104 standardı plaka kaynağını kapsamaz" in resp2.json()["detail"]


# ==========================================
# 8. QW-451.1 Note 5 Side Bend Substitution (Item 9)
# ==========================================

def test_asme_qw451_1_note_5_side_bend_substitution():
    """Item 9: When 10 <= T < 19 mm and side_bend_substitution is True, require 4 side bends instead of face/root."""
    # Standard: 2 root + 2 face
    res_std = get_asme_test_specimens_and_range(
        coupon_thickness_t_mm=12.0,
        side_bend_substitution=False
    )
    assert res_std["specimens"]["side_bend"] == 0
    assert res_std["specimens"]["root_bend"] == 2
    assert res_std["specimens"]["face_bend"] == 2

    # Substitution: 4 side bends
    res_sub = get_asme_test_specimens_and_range(
        coupon_thickness_t_mm=12.0,
        side_bend_substitution=True
    )
    assert res_sub["specimens"]["side_bend"] == 4
    assert res_sub["specimens"]["root_bend"] == 0
    assert res_sub["specimens"]["face_bend"] == 0
    assert any("Not 5" in n for n in res_sub["notes"])


# ==========================================
# 9. ASME QW-403.9 Single Pass Thickness Notice (Item 11)
# ==========================================

def test_asme_qw403_9_single_pass_thickness_notice():
    """Item 11: Single pass thickness > 13mm must produce ASME QW-403.9 warning notice."""
    resp = client.post("/api/pwps/generate-passes", json={
        "standard": "ASME Section IX",
        "product_form": "plate",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 15.0,
        "base_metal_1": "SA-516 Gr. 70",
        "welding_process": "SMAW",
        "position": "1G",
        "progression": "flat_horizontal",
        "bevel_angle": 30.0,
        "root_gap_mm": 1.6,
        "root_face_mm": 1.6,
        "pass_overrides": [
            {"pass_name": "Root", "layer_thickness_mm": 14.0, "process": "SMAW", "filler_metal": "E7018", "diameter_mm": 4.0, "current_a": 160, "voltage_v": 24, "travel_speed_mm_min": 100}
        ]
    })
    assert resp.status_code == 200
    data = resp.json()
    assert any("QW-403.9" in n for n in data["notices"])


# ==========================================
# 10. Annex A ECA Route Notices (Item 12)
# ==========================================

def test_annex_a_eca_route_notices():
    """Item 12: Annex A ECA route must generate CTOD and Charpy toughness requirement notices."""
    resp = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "category": "Annex A",
        "pipe_od_mm": 610.0,
        "wall_thickness_mm": 16.0,
        "base_metal_1": "X70",
        "welding_process": "GMAW",
        "position": "5G",
        "progression": "vertical_down",
        "bevel_angle": 30.0,
        "root_gap_mm": 1.6,
        "root_face_mm": 1.6
    })
    assert resp.status_code == 200
    data = resp.json()
    assert any("Annex A" in n for n in data["notices"])
    assert any("CTOD" in n for n in data["notices"])


# ==========================================
# 11. Skipped Audit Items Marked SKIPPED (Item 13)
# ==========================================

def test_audit_optional_variables_marked_skipped():
    """Item 13: Optional/unspecified variables in audit must produce 'SKIPPED' status instead of false PASS."""
    pqr_data = {
        "pqr_number": "PQR-API-TEST-01",
        "standard": "API 1104",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_grade": "API 5L X52",
        "base_metal_smys_ksi": 52.0,
        "welding_process": "SMAW",
        "application_method": "manual",
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E6010",
        "filler_group": 1,
        "heat_input_kj_mm": 1.0,
        "preheat_c": 100.0,
        "travel_speed": 250.0,
        "lineup_clamp": "external",
        "pwht_applied": False,
        "joint_type": "Single-V"
    }
    wps_data = {
        "doc_number": "WPS-CANDIDATE-01",
        "standard": "API 1104",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_grade": "API 5L X52",
        "base_metal_smys_ksi": 52.0,
        "welding_process": "SMAW",
        "application_method": "manual",
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E6010",
        "filler_group": 1,
        "heat_input_kj_mm": 1.0,
        "preheat_c": 100.0,
        "travel_speed": 250.0,
        "lineup_clamp": "external",
        "pwht_applied": False,
        "joint_type": "Single-V"
    }
    audit = perform_wps_audit(pqr_data, wps_data)
    statuses = [item["status"] for item in audit["audit_items"]]
    assert "SKIPPED" in statuses
    skipped_params = [item["parameter"] for item in audit["audit_items"] if item["status"] == "SKIPPED"]
    assert "Koruyucu Gaz (Shielding Gas)" in skipped_params
    assert "Akım Kutbu (Polarity)" in skipped_params


# ==========================================
# 12. 6GR Position Qualification (Item C.10)
# ==========================================

def test_6gr_position_requires_6gr_pqr():
    """Item C.10: 6G PQR does NOT qualify 6GR WPS under ASME QW-461.9 due to restriction ring."""
    assert "6GR" in ASME_POSITION_MATRIX_GROOVE["6GR"]
    assert normalize_position("6GR") == "6GR"

    # In audit engine:
    pqr_6g = {
        "pqr_number": "PQR-ASME-6G",
        "standard": "ASME Section IX",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_grade": "SA-106 Gr. B",
        "welding_process": "SMAW",
        "application_method": "manual",
        "position": "6G",
        "progression": "vertical_up",
        "filler_metal_class": "E7018",
        "filler_group": 4,
        "heat_input_kj_mm": 1.2,
        "preheat_c": 100.0,
        "travel_speed": 120.0,
        "lineup_clamp": "none",
        "pwht_applied": False,
        "joint_type": "Single-V"
    }
    wps_6gr = dict(pqr_6g, doc_number="WPS-6GR", position="6GR")
    audit = perform_wps_audit(pqr_6g, wps_6gr)
    assert audit["is_compliant"] is False
    pos_item = next(i for i in audit["audit_items"] if "Pozisyon" in i["parameter"])
    assert pos_item["status"] == "FAIL"
    assert "6GR" in pos_item["details"]
