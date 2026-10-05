import pytest
from backend.engines.api1104_engine import (
    get_api1104_qualified_thickness_range, 
    get_api1104_qualified_diameter_range
)
from backend.engines.audit_engine import perform_wps_audit

def test_api1104_thickness_ranges_cat1():
    # Case 1: t < 3.9 mm -> [t, 2t]
    r1 = get_api1104_qualified_thickness_range(3.0, "Category I")
    assert r1["t_min_mm"] == 3.0
    assert r1["t_max_mm"] == 6.0
    assert not r1["is_unlimited"]

    # Case 2: 3.9 <= t <= 25.4 mm -> [3.9 mm, 2t]
    r2 = get_api1104_qualified_thickness_range(10.0, "Category I")
    assert r2["t_min_mm"] == 3.90
    assert r2["t_max_mm"] == 20.0

    # Case 3: t > 25.4 mm -> [0.5t, unlimited]
    r3 = get_api1104_qualified_thickness_range(30.0, "Category I")
    assert r3["t_min_mm"] == 15.0
    assert r3["t_max_mm"] is None
    assert r3["is_unlimited"]

def test_api1104_thickness_ranges_cat2():
    # Category II: +/- 25% of nominal thickness
    r = get_api1104_qualified_thickness_range(10.0, "Category II")
    assert r["t_min_mm"] == 7.5
    assert r["t_max_mm"] == 12.5

def test_api1104_diameter_manual_vs_mechanized():
    # Manual: diameter is NOT an essential variable
    r_man = get_api1104_qualified_diameter_range(219.1, application_method="manual")
    assert not r_man["is_essential"]
    assert "Tüm Çaplar" in r_man["display_range"]

    # Mechanized: D < 323.9 mm -> [0.5D, 2.0D]
    r_mech_small = get_api1104_qualified_diameter_range(200.0, application_method="mechanized")
    assert r_mech_small["is_essential"]
    assert r_mech_small["d_min_mm"] == 100.0
    assert r_mech_small["d_max_mm"] == 400.0

    # Mechanized: D >= 323.9 mm -> [0.5D, unlimited]
    r_mech_large = get_api1104_qualified_diameter_range(400.0, application_method="mechanized")
    assert r_mech_large["is_essential"]
    assert r_mech_large["d_min_mm"] == 200.0
    assert r_mech_large["d_max_mm"] is None

    # Annex A: [-0.25D, +0.5D]
    r_annex = get_api1104_qualified_diameter_range(200.0, standard_route="annex_a")
    assert r_annex["is_essential"]
    assert r_annex["d_min_mm"] == 150.0
    assert r_annex["d_max_mm"] == 300.0

def test_audit_manual_vs_semiautomatic_violation():
    # Changing between manual and semiautomatic must trigger requalification (5.4.2.1.b)
    pqr = {
        "standard": "API 1104",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_smys_ksi": 42.0,
        "base_metal_grade": "X42",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "category": "Category I"
    }
    wps = {
        "standard": "API 1104",
        "application_method": "semiautomatic",  # Changed!
        "welding_process": "SMAW",
        "base_metal_smys_ksi": 42.0,
        "base_metal_grade": "X42",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "category": "Category I"
    }
    audit = perform_wps_audit(pqr, wps)
    assert not audit["is_compliant"]
    assert audit["overall_status"] == "REJECTED"
    assert any("5.4.2.1.b" in v for v in audit["violations"])

def test_audit_smys_higher_violation():
    # PQR on X52 cannot qualify WPS for X70
    pqr = {
        "standard": "API 1104",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_smys_ksi": 52.2,
        "base_metal_grade": "X52",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "category": "Category I"
    }
    wps = dict(pqr)
    wps["base_metal_smys_ksi"] = 70.3
    wps["base_metal_grade"] = "X70"

    audit = perform_wps_audit(pqr, wps)
    assert not audit["is_compliant"]
    assert any("5.4.2.2.a" in v for v in audit["violations"])

def test_audit_mechanized_diameter_rejection():
    # In mechanized welding, diameter out of [0.5D, 2D] should fail
    pqr = {
        "standard": "API 1104",
        "application_method": "mechanized",
        "standard_route": "section_12",
        "welding_process": "GMAW",
        "base_metal_smys_ksi": 60.0,
        "base_metal_grade": "X60",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 168.3,  # 6" pipe
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "ER70S-6",
        "filler_group": 5,
        "category": "Category I"
    }
    wps = dict(pqr)
    wps["pipe_od_mm"] = 508.0  # 20" pipe -> exceeds 2D (336.6 mm)

    audit = perform_wps_audit(pqr, wps)
    assert not audit["is_compliant"]
    assert any("Boru Çapı Kapsama İhlali" in v for v in audit["violations"])

def test_api1104_mechanized_thickness_table20():
    # Table 20 tier 1: t <= 4.8 mm -> [t, 2t]
    r1 = get_api1104_qualified_thickness_range(4.0, application_method="mechanized")
    assert r1["t_min_mm"] == 4.0
    assert r1["t_max_mm"] == 8.0

    # Table 20 tier 2: 4.8 < t <= 9.5 mm -> [4.8 mm, 2t]
    r2 = get_api1104_qualified_thickness_range(6.0, application_method="mechanized")
    assert r2["t_min_mm"] == 4.80
    assert r2["t_max_mm"] == 12.0

    # Table 20 tier 3: 9.5 < t < 25.4 mm -> [0.5t, 2t]
    r3 = get_api1104_qualified_thickness_range(12.0, application_method="mechanized")
    assert r3["t_min_mm"] == 6.0
    assert r3["t_max_mm"] == 24.0

    # Table 20 tier 4: t >= 25.4 mm -> [0.5t, unlimited]
    r4 = get_api1104_qualified_thickness_range(30.0, application_method="mechanized")
    assert r4["t_min_mm"] == 15.0
    assert r4["t_max_mm"] is None
    assert r4["is_unlimited"]

def test_api1104_annex_a_thickness_range():
    # API 1104 Table A.1 & Clause A.3.2.2.g: delta = 3.18 mm (+/-0.125 in), no 10% rule
    # t = 10.0 mm -> [6.82 mm, 13.18 mm]
    r1 = get_api1104_qualified_thickness_range(10.0, standard_route="annex_a")
    assert r1["t_min_mm"] == 6.82
    assert r1["t_max_mm"] == 13.18

    # t = 40.0 mm -> [36.82 mm, 43.18 mm] (exact +/-3.18 mm, NOT +/-4.0 mm)
    r2 = get_api1104_qualified_thickness_range(40.0, standard_route="annex_a")
    assert r2["t_min_mm"] == 36.82
    assert r2["t_max_mm"] == 43.18

def test_audit_pwht_and_polarity_violations():
    pqr = {
        "standard": "API 1104",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_smys_ksi": 52.2,
        "base_metal_grade": "X52",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "category": "Category I",
        "pwht_applied": False,
        "polarity": "DCEP"
    }
    # Test PWHT addition violation
    wps_pwht = dict(pqr)
    wps_pwht["pwht_applied"] = True
    audit_pwht = perform_wps_audit(pqr, wps_pwht)
    assert not audit_pwht["is_compliant"]
    assert any("PWHT" in v for v in audit_pwht["violations"])

    # Test polarity change violation
    wps_pol = dict(pqr)
    wps_pol["polarity"] = "DCEN"
    audit_pol = perform_wps_audit(pqr, wps_pol)
    assert not audit_pol["is_compliant"]
    assert any("Polarite" in v for v in audit_pol["violations"])

def test_audit_e7018_1_toughness_suffix_accepted():
    pqr = {
        "standard": "API 1104",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_smys_ksi": 52.2,
        "base_metal_grade": "X52",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "category": "Category II"
    }
    wps = dict(pqr)
    wps["filler_metal_class"] = "E7018-1"
    audit = perform_wps_audit(pqr, wps)
    assert audit["is_compliant"]
    assert audit["overall_status"] == "APPROVED"
