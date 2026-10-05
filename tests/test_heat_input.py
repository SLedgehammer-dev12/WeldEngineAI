import pytest
from backend.engines.heat_input import (
    calculate_heat_input_standard,
    calculate_heat_input_waveform_energy,
    calculate_heat_input_waveform_power,
    check_heat_input_category2_compliance,
    evaluate_annex_b_burn_through,
    calculate_annex_b_max_hardness
)

def test_calculate_heat_input_standard():
    # V = 24 V, A = 140 A, S = 200 mm/min
    # HI = (60 * 24 * 140) / (1000 * 200) = 201600 / 200000 = 1.008 kJ/mm
    hi = calculate_heat_input_standard(24.0, 140.0, 200.0)
    assert hi == 1.008

def test_waveform_energy_and_power():
    # Equation 2: E_I = 150 kJ, L = 150 mm -> 1.0 kJ/mm
    hi_e = calculate_heat_input_waveform_energy(150.0, 150.0)
    assert hi_e == 1.0

    # Equation 3: P_I = 3000 W, Ts = 40 s, L = 120 mm -> (3000 * 40)/(1000 * 120) = 1.0 kJ/mm
    hi_p = calculate_heat_input_waveform_power(3000.0, 40.0, 120.0)
    assert hi_p == 1.0

def test_category2_heat_input_tolerance():
    # PQR = 1.0 kJ/mm. WPS = 1.15 kJ/mm (+15%) -> PASS
    c1 = check_heat_input_category2_compliance(1.0, 1.15)
    assert c1["is_compliant"]
    assert c1["min_allowed_kj_mm"] == 0.8
    assert c1["max_allowed_kj_mm"] == 1.2

    # WPS = 1.25 kJ/mm (+25%) -> FAIL
    c2 = check_heat_input_category2_compliance(1.0, 1.25)
    assert not c2["is_compliant"]
    assert "UYGUNSUZLUK" in c2["message"]

def test_annex_b_burn_through_evaluation():
    # Thin wall (3.5 mm) with high heat input (1.2 kJ/mm) -> Critical risk
    r1 = evaluate_annex_b_burn_through(remaining_wall_thickness_mm=3.5, heat_input_kj_mm=1.2)
    assert r1["is_thin_wall"]
    assert r1["risk_level"] == "CRITICAL_BURN_THROUGH_RISK"

    # Thin wall (5.0 mm) with low safe heat input (0.7 kJ/mm) -> SAFE
    r2 = evaluate_annex_b_burn_through(remaining_wall_thickness_mm=5.0, heat_input_kj_mm=0.7)
    assert r2["is_thin_wall"]
    assert r2["risk_level"] == "SAFE"

def test_annex_b_table_b4_hardness():
    # ts = 10.3 mm (0.406 in), ta = 10.3 mm -> te = 10.3 mm, CE = 0.40
    # From API 1104 example in Table B.4: for 0.406" (10.31 mm) and CE 0.40, HV10 ~ 313
    hv = calculate_annex_b_max_hardness(10.31, 10.31, 0.40, "any_process")
    assert 305 <= hv <= 320
