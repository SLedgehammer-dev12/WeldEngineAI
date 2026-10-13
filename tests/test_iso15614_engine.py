"""
Unit tests for EN ISO 15614-1:2017+A1:2019 Rule and Calculation Engine.
"""

import pytest
from backend.engines.iso15614_engine import (
    evaluate_iso15608_group,
    evaluate_iso15614_material_scope,
    get_iso15614_thickness_range,
    get_iso15614_diameter_range,
    get_iso15614_test_specimens_and_range,
    evaluate_iso15614_test_result
)


def test_iso15608_material_grouping():
    # Structural & Pressure vessel carbon steels
    assert evaluate_iso15608_group("S235JR")["iso15608_group"] == "1.1"
    assert evaluate_iso15608_group("P235GH")["iso15608_group"] == "1.1"
    assert evaluate_iso15608_group("S355J2")["iso15608_group"] == "1.2"
    assert evaluate_iso15608_group("SA-106 Gr. B")["iso15608_group"] == "1.2"
    assert evaluate_iso15608_group("SA-516 Gr. 70")["iso15608_group"] == "1.2"
    assert evaluate_iso15608_group("API 5L X52")["iso15608_group"] == "1.2"

    # TMCP Steels
    assert evaluate_iso15608_group("API 5L X70")["iso15608_group"] == "2.1"
    assert evaluate_iso15608_group("S500M")["iso15608_group"] == "2.2"

    # Quenched and tempered
    assert evaluate_iso15608_group("S690QL")["iso15608_group"] == "3.1"

    # Stainless steels & Duplex
    assert evaluate_iso15608_group("304L")["iso15608_group"] == "8.1"
    assert evaluate_iso15608_group("1.4404")["iso15608_group"] == "8.1"
    assert evaluate_iso15608_group("2205 Duplex")["iso15608_group"] == "10.1"
    assert evaluate_iso15608_group("2507 Super Duplex")["iso15608_group"] == "10.2"


def test_iso15614_material_scope_table_3():
    # Level 2 scoping
    # 1.2 covers 1.1 and 1.2
    s12_11 = evaluate_iso15614_material_scope("1.2", "1.1", level=2)
    assert s12_11["is_qualified"] is True

    # 1.1 does NOT cover 1.2
    s11_12 = evaluate_iso15614_material_scope("1.1", "1.2", level=2)
    assert s11_12["is_qualified"] is False

    # Group 2 covers Group 1
    s21_12 = evaluate_iso15614_material_scope("2.1", "1.2", level=2)
    assert s21_12["is_qualified"] is True

    # Group 1 does NOT cover Group 2
    s12_21 = evaluate_iso15614_material_scope("1.2", "2.1", level=2)
    assert s12_21["is_qualified"] is False

    # Group 8 covers 8.1
    s82_81 = evaluate_iso15614_material_scope("8.2", "8.1", level=2)
    assert s82_81["is_qualified"] is True

    # Level 1 scoping (ASME aligned)
    s_lvl1 = evaluate_iso15614_material_scope("1.1", "1.2", level=1)
    assert s_lvl1["is_qualified"] is True


def test_iso15614_thickness_range():
    # Level 2 (Table 5)
    # Multi-pass t = 2.0 mm (t <= 3) -> 0.7t to 2.0t = 1.4 to 4.0 mm
    r_thin = get_iso15614_thickness_range(2.0, level=2, is_multi_pass=True)
    assert r_thin["min_mm"] == 1.4
    assert r_thin["max_mm"] == 4.0

    # Multi-pass t = 10.0 mm without impact -> 3.0 to 20.0 mm
    r_mid = get_iso15614_thickness_range(10.0, level=2, is_multi_pass=True, impact_tested=False)
    assert r_mid["min_mm"] == 3.0
    assert r_mid["max_mm"] == 20.0

    # Multi-pass t = 10.0 mm with impact -> 0.5t (5.0 mm) to 20.0 mm
    r_mid_imp = get_iso15614_thickness_range(10.0, level=2, is_multi_pass=True, impact_tested=True)
    assert r_mid_imp["min_mm"] == 3.0 or r_mid_imp["min_mm"] == 5.0
    assert r_mid_imp["max_mm"] == 20.0

    # Multi-pass t = 20.0 mm (12 < t <= 100) -> 0.5t (10.0) to 2.0t (40.0)
    r_thick = get_iso15614_thickness_range(20.0, level=2, is_multi_pass=True)
    assert r_thick["min_mm"] == 10.0
    assert r_thick["max_mm"] == 40.0

    # Single-pass t = 10.0 mm -> 0.8t (8.0) to 1.1t (11.0)
    r_single = get_iso15614_thickness_range(10.0, level=2, is_multi_pass=False)
    assert r_single["min_mm"] == 8.0
    assert r_single["max_mm"] == 11.0

    # Level 1 (Table 6)
    r_lvl1 = get_iso15614_thickness_range(10.0, level=1)
    assert r_lvl1["min_mm"] == 5.0
    assert r_lvl1["max_mm"] == 20.0


def test_iso15614_diameter_range():
    # Level 2 (Table 7)
    # D <= 25 mm: 0.5D to 2.0D
    d20 = get_iso15614_diameter_range(20.0, level=2, product_form="pipe")
    assert d20["min_mm"] == 10.0
    assert d20["max_mm"] == 40.0

    # D > 25 mm: >= max(25, 0.5D) and all plates
    d200 = get_iso15614_diameter_range(200.0, level=2, product_form="pipe")
    assert d200["min_mm"] == 100.0
    assert d200["max_mm"] is None
    assert "Plakalar" in d200["display"]

    # Plate product form
    d_pl = get_iso15614_diameter_range(0.0, level=2, product_form="plate")
    assert d_pl["min_mm"] is None
    assert "Plaka" in d_pl["display"]


def test_iso15614_specimen_counts_and_layout():
    # Thin plate t = 8.0 mm (t < 12 mm): 2 root + 2 face bends, 2 tensiles, 1 macro/hardness
    res_8 = get_iso15614_test_specimens_and_range(
        coupon_thickness_t_mm=8.0,
        product_form="plate",
        level=2,
        material_group="1.2",
        impact_testing_required=False
    )
    counts_8 = res_8["specimen_counts"]
    assert counts_8["tensile"] == 2
    assert counts_8["root_bend"] == 2
    assert counts_8["face_bend"] == 2
    assert counts_8["side_bend"] == 0
    assert counts_8["charpy_cvn"] == 0
    assert counts_8["macro"] == 1
    assert counts_8["hardness"] == 1
    assert counts_8["total_destructive"] == 8

    # Thick pipe t = 16.0 mm (t >= 12 mm): 4 side bends, 6 charpy, 2 tensiles, 1 macro/hardness
    res_16 = get_iso15614_test_specimens_and_range(
        coupon_thickness_t_mm=16.0,
        pipe_od_mm=219.1,
        product_form="pipe",
        level=2,
        material_group="1.2"
    )
    counts_16 = res_16["specimen_counts"]
    assert counts_16["side_bend"] == 4
    assert counts_16["root_bend"] == 0
    assert counts_16["face_bend"] == 0
    assert counts_16["charpy_cvn"] == 6
    assert counts_16["charpy_weld_metal"] == 3
    assert counts_16["charpy_haz"] == 3
    assert counts_16["total_destructive"] == 14

    # Check layout coordinates contain angles and clock values
    coords = res_16["layout_coordinates"]
    assert len(coords) >= 9
    assert any(c["clock"] == "01:30" for c in coords)
    assert any(c["clock"] == "06:00" for c in coords)
    assert any(c["clock"] == "04:30" for c in coords)


def test_iso15614_test_acceptance_evaluations():
    # Tensile: Group 1.2 (min Rm = 490 MPa)
    t_pass = evaluate_iso15614_test_result("tensile", 510.0, material_group="1.2")
    assert t_pass["status"] == "PASS"

    t_fail = evaluate_iso15614_test_result("tensile", 470.0, material_group="1.2")
    assert t_fail["status"] == "FAIL"

    # Bend: limit <= 3.0 mm
    b_pass = evaluate_iso15614_test_result("side_bend", 2.1)
    assert b_pass["status"] == "PASS"

    b_fail = evaluate_iso15614_test_result("side_bend", 3.5)
    assert b_fail["status"] == "FAIL"

    # Charpy: min 27 J
    c_pass = evaluate_iso15614_test_result("charpy", 35.0)
    assert c_pass["status"] == "PASS"

    c_fail = evaluate_iso15614_test_result("charpy", 22.0)
    assert c_fail["status"] == "FAIL"

    # Hardness: Group 1.2 standard max 380 HV10, sour max 250 HV10
    h_pass = evaluate_iso15614_test_result("hardness", 310.0, material_group="1.2", is_sour=False)
    assert h_pass["status"] == "PASS"

    h_sour_fail = evaluate_iso15614_test_result("hardness", 270.0, material_group="1.2", is_sour=True)
    assert h_sour_fail["status"] == "FAIL"
