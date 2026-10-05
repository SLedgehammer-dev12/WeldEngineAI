import pytest
from backend.engines.asme_engine import (
    get_asme_test_specimens_and_range,
    evaluate_asme_p_number_scope,
    check_asme_ucs66_impact_requirement
)

def test_asme_thickness_ranges():
    # T = 8 mm -> Table QW-451.1 range is [1.5 mm, 16 mm]
    res = get_asme_test_specimens_and_range(coupon_thickness_t_mm=8.0)
    q = res["qualified_thickness_range"]
    assert q["min_base_metal_mm"] == 1.5
    assert q["max_base_metal_mm"] == 16.0
    assert q["max_weld_metal_mm"] == 16.0
    assert res["specimens"]["tensile"] == 2
    assert res["specimens"]["root_bend"] == 2
    assert res["specimens"]["face_bend"] == 2

def test_asme_side_bend_and_root_face_rules():
    # T = 15 mm -> Table QW-451.1 primary rule is 2 Face + 2 Root
    res_default = get_asme_test_specimens_and_range(coupon_thickness_t_mm=15.0)
    assert res_default["specimens"]["face_bend"] == 2
    assert res_default["specimens"]["root_bend"] == 2
    assert res_default["specimens"]["side_bend"] == 0

    # T = 15 mm with Note 5 substitution -> 4 Side Bends
    res_sub = get_asme_test_specimens_and_range(coupon_thickness_t_mm=15.0, side_bend_substitution=True)
    assert res_sub["specimens"]["side_bend"] == 4
    assert res_sub["specimens"]["root_bend"] == 0
    assert res_sub["specimens"]["face_bend"] == 0

    # T = 25 mm (T >= 19 mm) -> 4 Side Bends mandatory
    res_thick = get_asme_test_specimens_and_range(coupon_thickness_t_mm=25.0)
    assert res_thick["specimens"]["side_bend"] == 4

def test_asme_note3_process_restriction_and_over_150mm():
    # T = 40 mm with SMAW (Note 3 eligible) -> Max = 200 mm
    res_smaw = get_asme_test_specimens_and_range(coupon_thickness_t_mm=40.0, welding_process="SMAW")
    assert res_smaw["qualified_thickness_range"]["max_base_metal_mm"] == 200.0

    # T = 40 mm with FCAW (not in Note 3) -> Max = 2T = 80 mm
    res_fcaw = get_asme_test_specimens_and_range(coupon_thickness_t_mm=40.0, welding_process="FCAW")
    assert res_fcaw["qualified_thickness_range"]["max_base_metal_mm"] == 80.0

    # T = 160 mm (T >= 150 mm row) -> Max = 1.33T = 212.8 mm
    res_160 = get_asme_test_specimens_and_range(coupon_thickness_t_mm=160.0)
    assert res_160["qualified_thickness_range"]["max_base_metal_mm"] == 212.8

def test_asme_impact_test_thickness_constraint():
    # QW-403.6: When impact test is required, for 6 <= T < 16 mm, min thickness is T!
    res = get_asme_test_specimens_and_range(coupon_thickness_t_mm=10.0, impact_testing_required=True)
    q = res["qualified_thickness_range"]
    assert q["min_base_metal_mm"] == 10.0  # Constrained to T, not 5 mm!
    assert res["specimens"]["charpy_impact"] == 6

def test_asme_p_number_and_group_number():
    # Non-impact: P1 Gr 1 qualifies P1 Gr 2
    e1 = evaluate_asme_p_number_scope(1, 1, 1, 2, impact_testing_required=False)
    assert e1["is_compliant"]

    # Impact testing required: QW-403.5 Group number is essential variable!
    e2 = evaluate_asme_p_number_scope(1, 1, 1, 2, impact_testing_required=True)
    assert not e2["is_compliant"]
    assert "QW-403.5" in e2["details"]

def test_asme_ucs66_and_uha51_screening():
    # Carbon steel: SA-106 Gr B, Curve B. For 10 mm, exempt is -7°C. MDMT = -25°C -> Impact required!
    chk = check_asme_ucs66_impact_requirement("SA-106 Gr. B", thickness_mm=10.0, mdmt_celsius=-25.0)
    assert chk["requires_impact_test"]
    assert chk["curve"] == "B"

    # Carbon steel: MDMT = 0°C -> exempt
    chk2 = check_asme_ucs66_impact_requirement("SA-106 Gr. B", thickness_mm=10.0, mdmt_celsius=0.0)
    assert not chk2["requires_impact_test"]

    # Austenitic Stainless Steel: SA-312 TP304 under Part UHA-51 is exempt at -50°C
    chk_ss = check_asme_ucs66_impact_requirement("SA-312 TP304", thickness_mm=10.0, mdmt_celsius=-50.0)
    assert not chk_ss["requires_impact_test"]
    assert "UHA-51" in chk_ss["governing_code"]

def test_asme_impact_details_and_layout_locations():
    # 10 mm coupon with impact testing required
    res = get_asme_test_specimens_and_range(coupon_thickness_t_mm=10.0, impact_testing_required=True, product_form="pipe")
    assert res["impact_details"] is not None
    assert res["impact_details"]["total_specimens"] == 6
    assert res["impact_details"]["weld_metal_specimens"] == 3
    assert res["impact_details"]["haz_specimens"] == 3
    assert res["total_destructive_count"] == 12  # 2 tensile + 4 bends + 6 charpy
    
    # Check layout coordinates contain Charpy at 03:00 and 09:00
    cvn_locs = [loc for loc in res["layout_coordinates"] if "cvn" in loc["id"].lower()]
    assert len(cvn_locs) == 2
    clocks = [loc["clock"] for loc in cvn_locs]
    assert "03:00" in clocks
    assert "09:00" in clocks
