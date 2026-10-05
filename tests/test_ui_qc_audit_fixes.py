"""
Comprehensive QC Audit & UI Regression Test Suite
Tests fixes for U1-U7 (UI inconsistencies) and E1-E4 (Engine accuracy).
"""

import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.audit_engine import (
    perform_wps_audit, 
    generate_audit_remediations
)
from backend.engines.audit.base import (
    normalize_position, 
    normalize_progression
)
from backend.engines.asme_engine import evaluate_asme_ucs66_impact_requirement
from backend.engines.thermal_engine import evaluate_recommended_interpass
from backend.engines.api1104_engine import get_api1104_test_specimens

client = TestClient(app)

def test_normalize_position_and_progression():
    """U1 & U7: Verifies position and progression normalization."""
    assert normalize_position("5G (Sabit)") == "5G"
    assert normalize_position("5G (Fixed Horizontal)") == "5G"
    assert normalize_position("1G (Döner)") == "1G"
    assert normalize_position("6G (Pipe Inclined 45°)") == "6G"
    assert normalize_position("6GR") == "6GR"
    assert normalize_position("6GR (Restricted)") == "6GR"
    assert normalize_position("2G (Sabit Dikey)") == "2G"
    assert normalize_position("3G") == "3G"
    assert normalize_position("4G") == "4G"

    assert normalize_progression("vertical_down") == "vertical_down"
    assert normalize_progression("Vertical-Down (Aşağı Yönlü)") == "vertical_down"
    assert normalize_progression("Vertical-Up (Yukarı Yönlü)") == "vertical_up"
    assert normalize_progression("dikey yukarı") == "vertical_up"


def test_asme_5g_pqr_does_not_qualify_2g_wps_via_ui_position_strings():
    """
    U1: Critical Field Test - 5G PQR must NEVER qualify 2G WPS under ASME Section IX Table QW-461.9,
    even when UI dropdown values e.g. '5G (Sabit)' or '2G (Sabit Dikey)' are supplied.
    """
    pqr_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "5G (Sabit)",
        "progression": "vertical_up",
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0,
        "filler_metal_class": "E7018"
    }
    wps_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "2G (Sabit Dikey)",
        "progression": "vertical_up",
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0,
        "filler_metal_class": "E7018"
    }
    audit = perform_wps_audit(pqr_data, wps_data)
    assert audit["overall_status"] == "REJECTED"
    assert audit["is_compliant"] is False
    pos_items = [i for i in audit["audit_items"] if "ASME Kaynak Pozisyonu" in i["parameter"]]
    assert len(pos_items) > 0
    assert pos_items[0]["status"] == "FAIL"
    assert "5G" in pos_items[0]["details"]
    assert "2G" in pos_items[0]["details"]


def test_asme_1g_pqr_does_not_qualify_5g_wps():
    """U1: 1G PQR must FAIL for 5G WPS under ASME QW-461.9."""
    pqr_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "1G (Döner)",
        "progression": "vertical_up",
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0,
        "filler_metal_class": "E7018"
    }
    wps_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "5G (Sabit)",
        "progression": "vertical_up",
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0,
        "filler_metal_class": "E7018"
    }
    audit = perform_wps_audit(pqr_data, wps_data)
    assert audit["overall_status"] == "REJECTED"
    pos_items = [i for i in audit["audit_items"] if "ASME Kaynak Pozisyonu" in i["parameter"]]
    assert pos_items[0]["status"] == "FAIL"


def test_e1_qw_405_3_backing_alone_does_not_exempt_progression():
    """
    E1: Under ASME Section IX QW-405.3, backing_used=True alone DOES NOT exempt
    downhill -> uphill progression change. Only backgouging to sound metal exempts root pass.
    """
    pqr_backing_only = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "3G",
        "progression": "vertical_down",
        "backing_used": True,
        "backgouged_root": False,
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0
    }
    wps_uphill = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "3G",
        "progression": "vertical_up",
        "backing_used": True,
        "backgouged_root": False,
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0
    }
    # Backing alone -> Must FAIL
    audit_backing = perform_wps_audit(pqr_backing_only, wps_uphill)
    prog_item = [i for i in audit_backing["audit_items"] if i["parameter"] == "Kaynak Yönü"][0]
    assert prog_item["status"] == "FAIL"
    assert "QW-405.1" in prog_item["rule"]

    # With root backgouged on the candidate WPS -> Must PASS per QW-405.3
    # (muafiyet, aday WPS'in kökünün oyulmasına bağlıdır; yalnız PQR bayrağı yetmez)
    pqr_backgouged = {**pqr_backing_only, "backgouged_root": True}
    wps_backgouged = {**wps_uphill, "backgouged_root": True}
    audit_bg = perform_wps_audit(pqr_backgouged, wps_backgouged)
    prog_item_bg = [i for i in audit_bg["audit_items"] if i["parameter"] == "Kaynak Yönü"][0]
    assert prog_item_bg["status"] == "PASS"
    assert "QW-405.3 İstisnası" in prog_item_bg["details"]

    # Yalnız PQR'da backgouge, WPS'te yok -> muafiyet uygulanmaz (FAIL)
    audit_pqr_only = perform_wps_audit(pqr_backgouged, wps_uphill)
    prog_item_pqr_only = [i for i in audit_pqr_only["audit_items"] if i["parameter"] == "Kaynak Yönü"][0]
    assert prog_item_pqr_only["status"] == "FAIL"


def test_u2_pqr_save_preserves_user_inputs():
    """U2: Tests that /api/pqr/save correctly persists user-specified process, position, progression, filler, and HI."""
    pqr_no = "PQR-TEST-U2-CUSTOM-01"
    payload = {
        "pqr_number": pqr_no,
        "standard": "API 1104",
        "manufacturing_type": "Girth Weld",
        "application_method": "semiautomatic",
        "category": "Category I",
        "pipe_od_mm": 168.3,
        "wall_thickness_mm": 7.11,
        "base_metal_1": "X65",
        "welding_process": "GMAW",
        "position": "6G",
        "progression": "vertical_up",
        "filler_metal_class": "ER70S-6",
        "filler_group": 4,
        "heat_input_min": 0.85,
        "heat_input_max": 1.15,
        "max_interpass_c": 190.0,
        "min_preheat_c": 50.0,
        "pwht_applied": True,
        "backgouged_root": True,
        "backing_used": False,
        "joint_type": "Compound-V",
        "test_results": {"tensile": "All Passed"}
    }
    save_resp = client.post("/api/pqr/save", json=payload)
    assert save_resp.status_code == 200
    assert save_resp.json()["success"] is True

    # Retrieve and verify persistence
    get_resp = client.get(f"/api/pqr/{pqr_no}")
    assert get_resp.status_code == 200
    rec = get_resp.json()
    assert rec["welding_process"] == "GMAW"
    assert rec["position"] == "6G"
    assert rec["progression"] == "vertical_up"
    assert rec["heat_input_min"] == 0.85
    assert rec["heat_input_max"] == 1.15
    assert rec["min_preheat_c"] == 50.0
    assert rec["pwht_applied"] == 1
    assert rec["joint_type"] == "Compound-V"


def test_u3_wps_filler_group_and_joint_type_audit():
    """U3: Verifies that changing filler group or joint type triggers audit FAIL/WARNING."""
    pqr_data = {
        "standard": "API 1104",
        "welding_process": "SMAW",
        "filler_group": 3,
        "filler_metal_class": "E7018",
        "joint_type": "Single-V",
        "category": "Category I",
        "base_metal_smys_ksi": 52.0,
        "wall_thickness_mm": 10.0,
        "position": "5G"
    }
    # Candidate WPS with different filler group (Grup 1 instead of 3) and different joint type
    wps_data_diff = {
        "standard": "API 1104",
        "welding_process": "SMAW",
        "filler_group": 1,
        "filler_metal_class": "E6010",
        "joint_type": "Compound-V",
        "wall_thickness_mm": 10.0,
        "position": "5G"
    }
    audit = perform_wps_audit(pqr_data, wps_data_diff)
    assert audit["overall_status"] == "REJECTED"
    filler_item = [i for i in audit["audit_items"] if "Sarf Malzeme Grubu" in i["parameter"]][0]
    assert filler_item["status"] == "FAIL"

    joint_item = [i for i in audit["audit_items"] if "Kaynak Ağzı Tasarımı" in i["parameter"]][0]
    assert joint_item["status"] == "FAIL"


def test_e2_sa53_gr_b_types_curve_assignment():
    """E2: SA-53 Gr. B Type F must be assigned Curve A; Type E/S must be assigned Curve B per UCS-66."""
    eval_f = evaluate_asme_ucs66_impact_requirement("SA-53 Gr. B (Type F - Furnace Butt Welded)", 10.0, 0.0)
    assert eval_f["curve"] == "A"
    assert eval_f["requires_impact_test"] is True  # Curve A 10mm exempt at +15°C, so 0°C requires test

    eval_es = evaluate_asme_ucs66_impact_requirement("SA-53 Gr. B (Type E/S - Seamless/ERW)", 10.0, 0.0)
    assert eval_es["curve"] == "B"
    assert eval_es["requires_impact_test"] is False  # Curve B 10mm exempt at -7°C, so 0°C is exempt


def test_e3_thermal_engine_sa516_gr70_labeled_as_company_spec():
    """E3: SA-516 Gr. 70 interpass 220°C rationale must explicitly state company engineering recommendation."""
    rec = evaluate_recommended_interpass("SA-516 Gr. 70", category="Category I")
    assert rec["interpass_temp_max_c"] == 220.0
    assert "Şirket Şartnamesi" in rec["rationale"]
    assert "250°C" in rec["rationale"]


def test_e4_pwps_thin_pipe_notice_and_u5_annex_b_macro_hardness():
    """
    E4 & U5:
    - Thin wall (<4.0mm) must emit engineering notice about omitting hot pass.
    - Annex B hot-tap route must calculate macro_hardness = 4.
    """
    # 1. Thin pipe generation
    resp_thin = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "manufacturing_type": "mainline",
        "pipe_od_mm": 60.3,
        "wall_thickness_mm": 3.2,
        "base_metal_1": "X52",
        "target_pass_count": 2
    })
    assert resp_thin.status_code == 200
    data_thin = resp_thin.json()
    assert any("İnce Kesit Bildirimi" in n for n in data_thin["notices"])

    # 2. Annex B generation
    resp_annex_b = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "manufacturing_type": "hot_tap",
        "category": "Annex B",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "hot_tap_fitting": "split_tee"
    })
    assert resp_annex_b.status_code == 200
    data_annex = resp_annex_b.json()
    forecast = data_annex["pqr_forecast"]
    assert forecast["is_annex_b"] is True
    assert forecast["specimens"]["macro_hardness"] == 4


def test_u6_remediations_include_actionable_autofix_for_all_violations():
    """U6: Every violation must produce a standard-based remediation recommendation and auto_fix_data."""
    pqr_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "5G",
        "progression": "vertical_up",
        "filler_metal_class": "E7018",
        "f_no": 4,
        "a_no": 1,
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0,
        "joint_type": "Single-V"
    }
    wps_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "position": "2G",  # 5G does not qualify 2G!
        "progression": "vertical_up",
        "filler_metal_class": "E7018",
        "base_metal_1": "SA-516 Gr. 70",
        "wall_thickness_mm": 10.0,
        "joint_type": "Compound-V"
    }
    audit = perform_wps_audit(pqr_data, wps_data)
    assert audit["overall_status"] == "REJECTED"
    assert len(audit["remediations"]) > 0

    # Verify that position violation remediation was generated
    pos_rem = [r for r in audit["remediations"] if "Pozisyon" in r["parameter"]][0]
    assert pos_rem["can_auto_fix"] is True
    assert pos_rem["auto_fix_data"]["position"] == "5G"
