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
    assert any("QW-170 / QW-451.1" in n for n in res["notes"])

def test_asme_charpy_subsize_sizing():
    # T = 8.0 mm -> 3/4 subsize (10 x 7.5 mm)
    res_8 = get_asme_test_specimens_and_range(coupon_thickness_t_mm=8.0, impact_testing_required=True, product_form="plate")
    cvn_8 = [loc for loc in res_8["layout_coordinates"] if "cvn" in loc["id"].lower()]
    assert len(cvn_8) == 2
    for loc in cvn_8:
        assert loc["dimensions"]["thickness_mm"] == 7.5
        assert "10 × 7.5 mm" in loc["dimensions"]["display_str"]
        assert "3/4 Alt Boy" in loc["dimensions"]["display_str"]

    # T = 4.0 mm -> 1/4 subsize (10 x 2.5 mm)
    res_4 = get_asme_test_specimens_and_range(coupon_thickness_t_mm=4.0, impact_testing_required=True, product_form="pipe")
    cvn_4 = [loc for loc in res_4["layout_coordinates"] if "cvn" in loc["id"].lower()]
    assert len(cvn_4) == 2
    for loc in cvn_4:
        assert loc["dimensions"]["thickness_mm"] == 2.5
        assert "10 × 2.5 mm" in loc["dimensions"]["display_str"]
        assert "1/4 Alt Boy" in loc["dimensions"]["display_str"]

    # T = 12.0 mm -> Full size (10 x 10 mm)
    res_12 = get_asme_test_specimens_and_range(coupon_thickness_t_mm=12.0, impact_testing_required=True, product_form="plate")
    cvn_12 = [loc for loc in res_12["layout_coordinates"] if "cvn" in loc["id"].lower()]
    for loc in cvn_12:
        assert loc["dimensions"]["thickness_mm"] == 10.0
        assert "10 × 10.0 mm" in loc["dimensions"]["display_str"]
        assert "Full-size" in loc["dimensions"]["display_str"]


def test_asme_ucs66_ratio_and_pwht_reductions():
    # SA-106 Gr. B (Curve B) at 10.0 mm -> Base exemption: -7.0°C
    # 1. Base check with R=1.0, PWHT=False -> MDMT = -15°C requires impact test
    base = check_asme_ucs66_impact_requirement("SA-106 Gr. B", thickness_mm=10.0, mdmt_celsius=-15.0, coincident_ratio=1.0, pwht_applied=False)
    assert base["base_exempt_temp_celsius"] == -7.0
    assert base["threshold_temp_celsius"] == -7.0
    assert base["requires_impact_test"] is True

    # 2. R=0.8 (Fig. UCS-66.1 reduction = 11.1°C) -> Threshold = -18.1°C -> MDMT = -15°C becomes EXEMPT!
    with_ratio = check_asme_ucs66_impact_requirement("SA-106 Gr. B", thickness_mm=10.0, mdmt_celsius=-15.0, coincident_ratio=0.8, pwht_applied=False)
    assert with_ratio["ratio_reduction_celsius"] == 11.1
    assert with_ratio["threshold_temp_celsius"] == -18.1
    assert with_ratio["requires_impact_test"] is False

    # 3. PWHT=True (UCS-68(c) bonus = 17°C) -> Threshold = -7.0 - 17.0 = -24.0°C -> MDMT = -20°C becomes EXEMPT!
    with_pwht = check_asme_ucs66_impact_requirement("SA-106 Gr. B", thickness_mm=10.0, mdmt_celsius=-20.0, coincident_ratio=1.0, pwht_applied=True)
    assert with_pwht["pwht_reduction_celsius"] == 17.0
    assert with_pwht["threshold_temp_celsius"] == -24.0
    assert with_pwht["requires_impact_test"] is False

    # 4. R=0.8 + PWHT=True -> Threshold = -7.0 - 11.1 - 17.0 = -35.1°C
    both = check_asme_ucs66_impact_requirement("SA-106 Gr. B", thickness_mm=10.0, mdmt_celsius=-30.0, coincident_ratio=0.8, pwht_applied=True)
    assert both["threshold_temp_celsius"] == -35.1
    assert both["requires_impact_test"] is False

    # 5. R <= 0.35 allows lower bound down to -105°C
    low_r = check_asme_ucs66_impact_requirement("SA-516 Gr. 70 (Normalized)", thickness_mm=10.0, mdmt_celsius=-80.0, coincident_ratio=0.3, pwht_applied=False)
    # Curve D at 10mm is -45°C. Reduction = 55.6°C -> -100.6°C
    assert low_r["curve"] == "D"
    assert low_r["ratio_reduction_celsius"] == 55.6
    assert low_r["threshold_temp_celsius"] == -100.6
    assert low_r["requires_impact_test"] is False


def test_asme_ucs66_api_endpoint():
    from fastapi.testclient import TestClient
    from backend.main import app

    client = TestClient(app)
    resp = client.get("/api/materials/asme-ucs66-check", params={
        "spec": "SA-106 Gr. B",
        "thickness_mm": 10.0,
        "mdmt_celsius": -20.0,
        "coincident_ratio": 0.8,
        "pwht_applied": "true"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["curve"] == "B"
    assert data["coincident_ratio"] == 0.8
    assert data["pwht_applied"] is True
    assert data["threshold_temp_celsius"] == -35.1
    assert data["requires_impact_test"] is False
    assert "Mühendislik Şerhi" in data["engineering_disclaimer"]


def test_qw451_deposited_weld_metal_conservative():
    """QW-451.1 deposited kolonu tam modellenmedi; aşırı nitelendirmemek için muhafazakâr 2t/1.33t."""
    r = get_asme_test_specimens_and_range(25.0, welding_process="SMAW", deposit_thickness_t_mm=20.0)
    assert r["qualified_thickness_range"]["max_weld_metal_mm"] == 40.0
    r2 = get_asme_test_specimens_and_range(200.0, welding_process="SMAW", deposit_thickness_t_mm=20.0)
    assert r2["qualified_thickness_range"]["max_weld_metal_mm"] == 26.6


def test_ucs68c_pwht_bonus_only_pno1():
    p1 = check_asme_ucs66_impact_requirement("SA-106 Gr. B", 25.0, -20.0, pwht_applied=True)
    assert p1["pwht_reduction_celsius"] == 17.0
    p4 = check_asme_ucs66_impact_requirement("SA-335 P11", 25.0, -20.0, pwht_applied=True)
    assert p4["pwht_reduction_celsius"] == 0.0
    # Yaygın P-No 1 ürün spec'i indirim almalı; SA-533 (P-No 11) alt-dizi tuzağına düşmemeli.
    assert check_asme_ucs66_impact_requirement("SA-105", 25.0, -20.0, pwht_applied=True)["pwht_reduction_celsius"] == 17.0
    assert check_asme_ucs66_impact_requirement("SA-533 Gr. B", 25.0, -20.0, pwht_applied=True)["pwht_reduction_celsius"] == 0.0
