import time
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.api1104_engine import get_api1104_test_specimens
from backend.engines.audit_engine import perform_wps_audit
from backend.engines.audit.base import get_ano_from_catalog, get_fno_from_catalog
from backend.engines.thermal_engine import calculate_recommended_preheat, get_complete_thermal_package
from backend.routes.pwps import build_pass_param

client = TestClient(app)

def test_asme_fcaw_note3_exclusion_and_process_propagation():
    """Item 1: FCAW is excluded from QW-451.1 Note 3 (Max is 2T, not 200 mm)."""
    # SMAW coupon T=50 mm -> Note 3 eligible -> Max base metal = 200 mm
    smaw_res = get_asme_test_specimens_and_range(50.0, welding_process="SMAW")
    assert smaw_res["qualified_thickness_range"]["max_base_metal_mm"] == 200.0

    # FCAW coupon T=50 mm -> Excluded from Note 3 -> Max base metal = 2T = 100 mm
    fcaw_res = get_asme_test_specimens_and_range(50.0, welding_process="FCAW")
    assert fcaw_res["qualified_thickness_range"]["max_base_metal_mm"] == 100.0

    # Audit engine propagation test:
    pqr = {
        "standard": "ASME Section IX",
        "welding_process": "FCAW",
        "wall_thickness_mm": 50.0,
        "base_metal_1": "SA-516 Gr. 70"
    }
    # WPS with T=120 mm should FAIL against FCAW T=50 mm (max 100 mm)
    wps_fail = {
        "standard": "ASME Section IX",
        "welding_process": "FCAW",
        "wall_thickness_mm": 120.0,
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit = perform_wps_audit(pqr, wps_fail)
    assert not audit["is_compliant"]
    assert any("QW-451.1" in v for v in audit["violations"])

def test_asme_deposit_thickness_t_vs_T_condition():
    """Item 2: Deposit thickness t >= 19 mm condition (not T >= 19 mm)."""
    # T=50 mm coupon with t=10 mm deposit: max weld deposit is 2t = 20 mm, NOT 200 mm!
    res_small_deposit = get_asme_test_specimens_and_range(50.0, welding_process="SMAW", deposit_thickness_t_mm=10.0)
    assert res_small_deposit["qualified_thickness_range"]["max_weld_metal_mm"] == 20.0

    # T=50 mm coupon with t=20 mm deposit: t >= 19 and T >= 38 -> max deposit = 200 mm
    res_large_deposit = get_asme_test_specimens_and_range(50.0, welding_process="SMAW", deposit_thickness_t_mm=20.0)
    assert res_large_deposit["qualified_thickness_range"]["max_weld_metal_mm"] == 200.0

def test_arc_energy_and_net_heat_input_separation():
    """Item 3: Pass calculation records both Arc Energy and Net Heat Input."""
    # SMAW: k = 0.80
    pass_obj = build_pass_param(
        pass_number=1,
        pass_name="Kök Paso",
        pass_type="root",
        classification="E7018",
        wall_thickness_mm=10.0,
        selected_brand="Lincoln Electric",
        default_process="SMAW"
    )
    assert pass_obj.arc_energy_kj_mm is not None
    assert pass_obj.net_heat_input_kj_mm is not None
    assert pass_obj.thermal_efficiency_k == 0.80
    assert abs(pass_obj.net_heat_input_kj_mm - round(0.80 * pass_obj.arc_energy_kj_mm, 3)) < 0.005

def test_a_number_catalog_derivation_audit():
    """Item 4: A-Number check looks up catalog and flags mismatch."""
    assert get_ano_from_catalog("E7018") == 1
    assert get_ano_from_catalog("ER308L") == 8

    pqr = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "filler_metal_class": "E7018", # Catalog A-1
        "wall_thickness_mm": 10.0,
        "base_metal_1": "SA-516 Gr. 70"
    }
    wps = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "filler_metal_class": "ER308L", # Catalog A-8
        "wall_thickness_mm": 10.0,
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit = perform_wps_audit(pqr, wps)
    assert not audit["is_compliant"]
    assert any("QW-404.5" in item["rule"] and item["status"] == "FAIL" for item in audit["audit_items"])

def test_asme_position_matrix_and_qw405_2():
    """Item 5: ASME QW-461.9 position matrix & QW-405.2 CVN requirement."""
    # 1G PQR does not qualify 5G WPS under QW-461.9
    pqr_1g = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "1G",
        "base_metal_1": "SA-516 Gr. 70"
    }
    wps_5g = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "5G",
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit = perform_wps_audit(pqr_1g, wps_5g)
    assert any("QW-461.9" in item["rule"] and item["status"] == "FAIL" for item in audit["audit_items"])

    # QW-405.2: When impact testing required, position is Supplementary Essential
    wps_cvn = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "3G",
        "impact_required": True,
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit_cvn = perform_wps_audit(pqr_1g, wps_cvn)
    assert any("QW-405.2" in item["rule"] and item["status"] == "FAIL" for item in audit_cvn["audit_items"])

def test_plate_form_pipe_od_bypass():
    """Item 6: Bypass pipe diameter check when product_form == 'plate'."""
    pqr = {
        "standard": "API 1104",
        "product_form": "plate",
        "application_method": "manual",
        "welding_process": "SMAW",
        "wall_thickness_mm": 12.0,
        "base_metal_1": "X52"
    }
    wps = {
        "standard": "API 1104",
        "product_form": "plate",
        "application_method": "manual",
        "welding_process": "SMAW",
        "wall_thickness_mm": 12.0,
        "pipe_od_mm": None, # No OD hack needed
        "base_metal_1": "X52"
    }
    audit = perform_wps_audit(pqr, wps)
    od_item = next(item for item in audit["audit_items"] if "Pipe OD" in item["parameter"])
    assert od_item["status"] == "PASS"
    assert "N/A" in od_item["rule"]

def test_missing_essential_variables_audit():
    """Item 7: Audit checks for backing, backing gas, waveform, temper-bead, post-heat, technique."""
    base_pqr = {
        "standard": "API 1104",
        "application_method": "manual",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "base_metal_1": "X52",
        "joint_type": "Single-V (Tek V)",
        "backing": True,
        "backing_gas": "Argon",
        "waveform_controlled": False,
        "temper_bead": True,
        "postheat_applied": True,
        "postheat_temp_c": 150.0
    }
    # Violate backing (removal)
    wps_bk = {**base_pqr, "backing": False}
    assert any("5.4.2.4" in v for v in perform_wps_audit(base_pqr, wps_bk)["violations"])

    # Violate backing gas (removal)
    wps_bg = {**base_pqr, "backing_gas": "None"}
    assert any("5.4.2.7.c" in v for v in perform_wps_audit(base_pqr, wps_bg)["violations"])

    # Violate waveform (switching to waveform)
    wps_wf = {**base_pqr, "waveform_controlled": True}
    assert any("5.4.2.8.b" in v for v in perform_wps_audit(base_pqr, wps_wf)["violations"])

    # Violate temper bead (deletion)
    wps_tb = {**base_pqr, "temper_bead": False}
    assert any("5.4.2.11" in v for v in perform_wps_audit(base_pqr, wps_tb)["violations"])

    # Violate post-heating (reduced temperature)
    wps_ph = {**base_pqr, "postheat_applied": True, "postheat_temp_c": 100.0}
    assert any("5.4.2.13" in v for v in perform_wps_audit(base_pqr, wps_ph)["violations"])

def test_small_diameter_full_section_tensile():
    """Item 10: OD <= 33.4 mm full-section tensile specimen exception per API 1104 §5.6.2.2."""
    # When SMYS > 42 ksi (e.g. X52), Table 3 requires tensile, and OD=25.4 mm <= 33.4 mm triggers full section
    res = get_api1104_test_specimens(od_mm=25.4, wall_thickness_mm=3.2, smys_ksi=52.0)
    shapes = [s.get("shape_type") for s in res["layout_coordinates"]]
    assert "full_section_tensile" in shapes
    full_sec_spec = next(s for s in res["layout_coordinates"] if s.get("shape_type") == "full_section_tensile")
    assert "5.6.2.2" in full_sec_spec["standard_ref"]
    assert "Tam Boru Kesiti" in full_sec_spec["dimensions"]["display_str"]

def test_thermal_engine_citation_and_mtc_inputs():
    """Item 9: P-No 4 citation to B31.3 Table 330.1.1, advisory label, and MTC CE input."""
    # P-No 4 low alloy steel
    res_p4 = calculate_recommended_preheat("SA-335 P11", wall_thickness_mm=15.0)
    assert "ASME B31.3 Tablo 330.1.1" in res_p4["rules_applied"]
    assert "ASME B31.3 Tablo 330.1.1" in res_p4["rationale"]

    # Carbon steel advisory label
    res_cs = calculate_recommended_preheat("X52", wall_thickness_mm=10.0)
    assert "advisory_label" in res_cs
    assert "Tavsiye Edilen" in res_cs["advisory_label"]

    # MTC CE override
    res_mtc = calculate_recommended_preheat("X52", wall_thickness_mm=10.0, mtc_ce=0.48)
    assert res_mtc["ce_iiw"] == 0.48
    assert res_mtc["preheat_temp_c"] >= 75.0 # Elevated due to high CE

def test_endpoint_validation_guards():
    """Item 12: Validation bounds for wall thickness and travel speed."""
    # Thickness <= 0
    resp_bad_t = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "wall_thickness_mm": 0.0,
        "pipe_od_mm": 219.1
    })
    assert resp_bad_t.status_code == 400

    # Travel speed <= 0
    resp_bad_s = client.post("/api/pwps/validate-param", params={
        "classification": "E7018",
        "diameter_mm": 3.2,
        "amperage": 120,
        "voltage": 24,
        "travel_speed_mm_min": 0
    })
    assert resp_bad_s.status_code == 400

def test_joint_design_compound_v_vs_u_j():
    """Item 1: Compound-V normalization must not falsely map to U_J_GROOVE."""
    # 1. Compound-V vs Compound-V -> PASS
    pqr_comp = {"standard": "API 1104", "joint_type": "Compound-V"}
    wps_comp = {"standard": "API 1104", "joint_type": "Compound-V"}
    audit1 = perform_wps_audit(pqr_comp, wps_comp)
    assert any(i["parameter"] == "Kaynak Ağzı Tasarımı (Joint Design)" and i["status"] == "PASS" for i in audit1["audit_items"])

    # 2. Compound-V vs Single-V -> FAIL
    wps_sv = {"standard": "API 1104", "joint_type": "Single-V"}
    audit2 = perform_wps_audit(pqr_comp, wps_sv)
    assert any(i["parameter"] == "Kaynak Ağzı Tasarımı (Joint Design)" and i["status"] == "FAIL" for i in audit2["audit_items"])

    # 3. Compound-V vs Single-U -> FAIL (must NOT both map to U_J_GROOVE)
    wps_su = {"standard": "API 1104", "joint_type": "Single-U"}
    audit3 = perform_wps_audit(pqr_comp, wps_su)
    assert any(i["parameter"] == "Kaynak Ağzı Tasarımı (Joint Design)" and i["status"] == "FAIL" for i in audit3["audit_items"])

    # 4. Square Butt vs Single-U -> FAIL (must not map Square to U_J_GROOVE)
    pqr_sq = {"standard": "API 1104", "joint_type": "Square Butt"}
    audit4 = perform_wps_audit(pqr_sq, wps_su)
    assert any(i["parameter"] == "Kaynak Ağzı Tasarımı (Joint Design)" and i["status"] == "FAIL" for i in audit4["audit_items"])

def test_f_number_catalog_unknown_produces_warning():
    """Item 2: Unknown filler without F-No must produce WARNING, not silent F-4 PASS."""
    pqr_unk = {
        "standard": "ASME Section IX",
        "filler_metal_class": "CUSTOM-TITANIUM-WIRE",
        "wall_thickness_mm": 10.0,
        "position": "1G",
        "base_metal_1": "SA-516 Gr. 70"
    }
    wps_unk = {
        "standard": "ASME Section IX",
        "filler_metal_class": "SPECIAL-NICKEL-ALLOY",
        "wall_thickness_mm": 10.0,
        "position": "1G",
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit = perform_wps_audit(pqr_unk, wps_unk)
    fno_items = [i for i in audit["audit_items"] if i["parameter"] == "ASME F-Number"]
    assert len(fno_items) == 1
    assert fno_items[0]["status"] == "WARNING"
    assert "F-Number belirlenemedi" in fno_items[0]["details"]

def test_asme_5g_does_not_qualify_2g():
    """Item 5: In Table QW-461.9, 5G pipe test does not qualify 2G horizontal groove."""
    pqr_5g = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "5G",
        "base_metal_1": "SA-516 Gr. 70"
    }
    wps_2g = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "2G",
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit = perform_wps_audit(pqr_5g, wps_2g)
    assert any(i["parameter"] == "ASME Kaynak Pozisyonu" and i["status"] == "FAIL" and "2G" in i["details"] for i in audit["audit_items"])

def test_asme_qw405_2_uphill_downhill_rules():
    """Item 3: QW-405.2 uphill qualifies other positions, downhill requires requalification."""
    # 6G uphill qualifies 1G flat under QW-405.2
    pqr_6g_up = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "6G",
        "progression": "vertical_up",
        "base_metal_1": "SA-516 Gr. 70"
    }
    wps_1g = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "1G",
        "progression": "flat",
        "impact_required": True,
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit1 = perform_wps_audit(pqr_6g_up, wps_1g)
    assert any(i["parameter"] == "ASME Kaynak Pozisyonu (QW-405.2 CVN)" and i["status"] == "PASS" for i in audit1["audit_items"])

    # 5G downhill to 5G uphill with CVN -> FAIL QW-405.2
    pqr_5g_down = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "5G",
        "progression": "vertical_down",
        "base_metal_1": "SA-516 Gr. 70"
    }
    wps_5g_up = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "5G",
        "progression": "vertical_up",
        "impact_required": True,
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit2 = perform_wps_audit(pqr_5g_down, wps_5g_up)
    assert any(i["parameter"] == "ASME Kaynak Pozisyonu (QW-405.2 CVN)" and i["status"] == "FAIL" for i in audit2["audit_items"])

def test_filler_suffix_stripping_precision():
    """Item 4: Suffix stripping preserves primary classification and avoids broad startswith matching."""
    from backend.engines.audit.base import get_ano_from_catalog, get_fno_from_catalog
    assert get_ano_from_catalog("E7018-1") == 1
    assert get_ano_from_catalog("E71T-1M") == 1
    # E71T-12M must NOT match E71T-1
    assert get_ano_from_catalog("E71T-12M") is None
    # E70 must NOT match E7018
    assert get_ano_from_catalog("E70") is None

def test_api1104_category_2_cvn_disclaimer_language():
    """Item 6: Category II CVN specimens must state company spec disclaimer."""
    from backend.engines.api1104_engine import get_api1104_test_specimens
    res = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.18, smys_ksi=52.0, is_category_2=True)
    assert res["specimens"]["charpy_cvn"] == 18
    # Check notes
    cat2_note = [n for n in res["notes"] if "Category II" in n][0]
    assert "şirket şartnamesi / proje spesifikasyonu ile teyit edilmelidir" in cat2_note
    # Check standards in details
    cat2 = res["category_2_cvn_details"]
    assert any("şirket şartnamesine tabidir" in s for s in cat2["standards"])

def test_pqr_backgouged_and_backing_db_persistence_and_audit():
    """Item 7: PQR backgouged_root and backing_used persistence and QW-405.3 root progression exception."""
    pqr_no = f"PQR-TEST-BG-{int(time.time())}"
    save_resp = client.post("/api/pqr/save", json={
        "pqr_number": pqr_no,
        "standard": "ASME Section IX",
        "manufacturing_type": "Girth Weld",
        "application_method": "manual",
        "category": "Standard",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "SA-516 Gr. 70",
        "welding_process": "SMAW",
        "position": "3G",
        "progression": "vertical_up",
        "filler_metal_class": "E7018",
        "backgouged_root": True,
        "backing_used": True,
        "joint_type": "Single-V",
        "test_results": {"tensile": "Passed"}
    })
    assert save_resp.status_code == 200
    assert save_resp.json()["success"] is True

    # List PQRs and check persistence
    list_resp = client.get("/api/pqr/list")
    assert list_resp.status_code == 200
    saved = [p for p in list_resp.json() if p["pqr_number"] == pqr_no][0]
    assert saved["backgouged_root"] == 1
    assert saved["backing_used"] == 1

    # Audit with QW-405.3 root pass exception: progression changed from up to down, but root backgouged
    pqr_audit_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "3G",
        "progression": "vertical_up",
        "backgouged_root": True,
        "base_metal_1": "SA-516 Gr. 70"
    }
    wps_audit_data = {
        "standard": "ASME Section IX",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "3G",
        "progression": "vertical_down",
        "backgouged_root": True,
        "base_metal_1": "SA-516 Gr. 70"
    }
    audit = perform_wps_audit(pqr_audit_data, wps_audit_data)
    prog_item = [i for i in audit["audit_items"] if i["parameter"] == "Kaynak Yönü"][0]
    assert prog_item["status"] == "PASS"
    assert "QW-405.3 İstisnası" in prog_item["details"]

