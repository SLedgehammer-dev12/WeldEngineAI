"""
Tests for Automated WPS Audit Remediation & Auto-Fix Cycle.
Verifies that:
1. Failed audit parameters accurately generate root-cause remediations and auto_fix_data.
2. Applying auto_fix_data successfully repairs candidate WPS parameters.
3. Subsequent re-audit converts REJECTED (FAIL) into APPROVED (PASS).
"""

import pytest
from backend.engines.audit_engine import perform_wps_audit

def test_remediation_smys_cycle():
    pqr = {
        "pqr_number": "PQR-REM-01",
        "standard": "API 1104",
        "standard_route": "section_5",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_grade": "X52",
        "base_metal_smys_ksi": 52.2,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "preheat_c": 20.0,
        "pwht_applied": False
    }
    # Failing WPS: X65 (65.3 ksi > 52.2 ksi)
    wps = dict(pqr, wps_number="WPS-REM-01", base_metal_grade="X65", base_metal_smys_ksi=65.3)
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"
    assert len(audit["remediations"]) > 0

    smys_rem = next(r for r in audit["remediations"] if "SMYS" in r["parameter"])
    assert smys_rem["can_auto_fix"] is True
    assert smys_rem["auto_fix_data"]["base_metal_grade"] == "X52"

    # Auto-Fix Cycle
    fixed_wps = dict(wps, **smys_rem["auto_fix_data"])
    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_application_method_cycle():
    pqr = {
        "pqr_number": "PQR-REM-02",
        "standard": "API 1104",
        "standard_route": "section_5",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_grade": "X52",
        "base_metal_smys_ksi": 52.2,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "preheat_c": 20.0,
        "pwht_applied": False
    }
    # Failing WPS: mechanized vs manual
    wps = dict(pqr, wps_number="WPS-REM-02", application_method="mechanized")
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"

    rem = next(r for r in audit["remediations"] if "Uygulama" in r["parameter"])
    assert rem["can_auto_fix"] is True
    assert rem["auto_fix_data"]["application_method"] == "manual"

    fixed_wps = dict(wps, **rem["auto_fix_data"])
    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_welding_process_cycle():
    pqr = {
        "pqr_number": "PQR-REM-03",
        "standard": "API 1104",
        "standard_route": "section_5",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_grade": "X52",
        "base_metal_smys_ksi": 52.2,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "preheat_c": 20.0,
        "pwht_applied": False
    }
    # Failing WPS: GTAW instead of SMAW
    wps = dict(pqr, wps_number="WPS-REM-03", welding_process="GTAW")
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"

    rem = next(r for r in audit["remediations"] if "Proses" in r["parameter"] or "Kaynak" in r["parameter"])
    assert rem["can_auto_fix"] is True
    assert rem["auto_fix_data"]["welding_process"] == "SMAW"

    fixed_wps = dict(wps, **rem["auto_fix_data"])
    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_progression_cycle():
    pqr = {
        "pqr_number": "PQR-REM-04",
        "standard": "API 1104",
        "standard_route": "section_5",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_grade": "X52",
        "base_metal_smys_ksi": 52.2,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "preheat_c": 20.0,
        "pwht_applied": False
    }
    # Failing WPS: uphill instead of downhill
    wps = dict(pqr, wps_number="WPS-REM-04", progression="vertical_up")
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"

    rem = next(r for r in audit["remediations"] if "Yön" in r["parameter"] or "Progression" in r["parameter"])
    assert rem["can_auto_fix"] is True
    assert rem["auto_fix_data"]["progression"] == "vertical_down"

    fixed_wps = dict(wps, **rem["auto_fix_data"])
    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_position_cycle():
    pqr = {
        "pqr_number": "PQR-REM-05",
        "standard": "API 1104",
        "standard_route": "section_5",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_grade": "X52",
        "base_metal_smys_ksi": 52.2,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "position": "1G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "preheat_c": 20.0,
        "pwht_applied": False
    }
    # Failing WPS: 5G fixed pipe with 1G roll PQR
    wps = dict(pqr, wps_number="WPS-REM-05", position="5G")
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"

    rem = next(r for r in audit["remediations"] if "Pozisyon" in r["parameter"])
    assert rem["can_auto_fix"] is True
    assert rem["auto_fix_data"]["position"] == "1G"

    fixed_wps = dict(wps, **rem["auto_fix_data"])
    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_mechanized_diameter_cycle():
    pqr = {
        "pqr_number": "PQR-REM-06",
        "standard": "API 1104",
        "standard_route": "section_12",
        "application_method": "mechanized",
        "welding_process": "GMAW",
        "base_metal_grade": "X65",
        "base_metal_smys_ksi": 65.3,
        "wall_thickness_mm": 12.7,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "ER70S-6",
        "filler_group": 3,
        "preheat_c": 50.0,
        "pwht_applied": False,
        "lineup_clamp": "internal",
        "travel_speed": 250.0
    }
    # Failing WPS: diameter 88.9 mm is < 0.5 * 219.1 = 109.55 mm
    wps = dict(pqr, wps_number="WPS-REM-06", pipe_od_mm=88.9)
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"

    rem = next(r for r in audit["remediations"] if "Çap" in r["parameter"])
    assert rem["can_auto_fix"] is True
    assert rem["auto_fix_data"]["pipe_od_mm"] == 219.1

    fixed_wps = dict(wps, **rem["auto_fix_data"])
    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_mechanized_clamp_and_speed_cycle():
    pqr = {
        "pqr_number": "PQR-REM-07",
        "standard": "API 1104",
        "standard_route": "section_12",
        "application_method": "mechanized",
        "welding_process": "GMAW",
        "base_metal_grade": "X65",
        "base_metal_smys_ksi": 65.3,
        "wall_thickness_mm": 12.7,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "ER70S-6",
        "filler_group": 3,
        "preheat_c": 50.0,
        "pwht_applied": False,
        "lineup_clamp": "internal",
        "travel_speed": 300.0
    }
    # Failing WPS: external clamp + speed 450 mm/min (+50% > 10%)
    wps = dict(pqr, wps_number="WPS-REM-07", lineup_clamp="external", travel_speed=450.0)
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"

    fixed_wps = dict(wps)
    for rem in audit["remediations"]:
        if rem["can_auto_fix"]:
            fixed_wps.update(rem["auto_fix_data"])

    assert fixed_wps["lineup_clamp"] == "internal"
    assert fixed_wps["travel_speed"] == 300.0

    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_asme_preheat_and_pwht_cycle():
    pqr = {
        "pqr_number": "PQR-REM-08",
        "standard": "ASME Section IX",
        "standard_route": "asme_ix",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_grade": "SA-106 Gr. B",
        "base_metal_smys_ksi": 35.0,
        "wall_thickness_mm": 12.0,
        "pipe_od_mm": 219.1,
        "position": "6G",
        "progression": "vertical_up",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "preheat_c": 150.0,
        "pwht_applied": False
    }
    # Failing WPS: preheat dropped to 50°C (100°C drop > 55°C limit) & PWHT added
    wps = dict(pqr, wps_number="WPS-REM-08", preheat_c=50.0, pwht_applied=True)
    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"

    fixed_wps = dict(wps)
    for rem in audit["remediations"]:
        if rem["can_auto_fix"]:
            fixed_wps.update(rem["auto_fix_data"])

    assert fixed_wps["preheat_c"] >= 95.0
    assert fixed_wps["pwht_applied"] is False

    re_audit = perform_wps_audit(pqr, fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"


def test_remediation_compound_multifailure_auto_fix_all():
    pqr = {
        "pqr_number": "PQR-REM-MULTI",
        "standard": "API 1104",
        "standard_route": "section_5",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_grade": "X52",
        "base_metal_smys_ksi": 52.2,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E7018",
        "filler_group": 3,
        "preheat_c": 100.0,
        "pwht_applied": False
    }
    # Multi-failing WPS: SMYS (X65), Position (1G), Progression (up), Process (GTAW)
    wps = dict(
        pqr,
        wps_number="WPS-REM-MULTI",
        base_metal_grade="X65",
        base_metal_smys_ksi=65.3,
        position="1G",
        progression="vertical_up",
        welding_process="GTAW"
    )

    audit = perform_wps_audit(pqr, wps)
    assert audit["overall_status"] == "REJECTED"
    assert len(audit["violations"]) >= 3

    # Compound Auto-Fix
    auto_fixed_wps = dict(wps)
    for rem in audit["remediations"]:
        if rem["can_auto_fix"]:
            auto_fixed_wps.update(rem["auto_fix_data"])

    re_audit = perform_wps_audit(pqr, auto_fixed_wps)
    assert re_audit["overall_status"] == "APPROVED"
    assert len(re_audit["violations"]) == 0
