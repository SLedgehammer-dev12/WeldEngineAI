"""Postheat / hidrojen bake-out taraması testleri (CR-THERMO-2.1 / B.1).

Sayısal öneri yalnız kaynaklı kurallardan üretilir:
- ASME B31.8 B824.5 (kullanılmış + sour boru): 204 °C / 20 dk.
- EN 1011-2 C.3.5 örneği (yüksek mukavemet + t>30 + SAW): 250 °C / 2 sa.
"""

from backend.engines.audit_engine import perform_wps_audit
from backend.engines.thermal_engine import (
    evaluate_postheat_requirement,
    get_complete_thermal_package,
)


def test_b8245_used_sour_pipe():
    r = evaluate_postheat_requirement("X52", 10.0, used_pipe=True, sour_service=True)
    assert r["postheat_recommended"] is True
    assert r["soak_temp_c"] == 204.0
    assert r["soak_time_min"] == 20.0
    assert any("B824.5" in rule for rule in r["rules_applied"])


def test_en1011_c35_example_high_strength_thick_saw():
    r = evaluate_postheat_requirement("X70", 35.0, welding_process="SAW")
    assert r["postheat_recommended"] is True
    assert r["soak_temp_c"] == 250.0
    assert r["soak_time_min"] == 120.0


def test_no_drivers_no_numbers():
    r = evaluate_postheat_requirement("X52", 8.0)
    assert r["postheat_recommended"] is False
    assert r["consider_postheat"] is False
    assert r["soak_temp_c"] is None
    assert "5.4.2.13" in r["essential_variable_note"]
    assert "QW-406.11" in r["essential_variable_note"]


def test_consider_flag_without_numbers():
    r = evaluate_postheat_requirement("X70", 25.0, is_cellulosic=True)
    assert r["postheat_recommended"] is False
    assert r["consider_postheat"] is True
    assert r["soak_temp_c"] is None


def test_package_includes_postheat():
    pkg = get_complete_thermal_package(
        standard="API 1104", base_metal="X52", wall_thickness_mm=10.0
    )
    assert "postheat" in pkg
    assert pkg["postheat"]["postheat_recommended"] is False


def _audit_pair(**over):
    base = {
        "standard": "API 1104",
        "category": "Category I",
        "application_method": "manual",
        "welding_process": "SMAW",
        "wall_thickness_mm": 10.0,
        "position": "5G",
        "progression": "vertical_down",
        "preheat_c": 50.0,
        "max_interpass_c": 180.0,
    }
    pqr = dict(base)
    wps = dict(base)
    pqr.update(over.get("pqr", {}))
    wps.update(over.get("wps", {}))
    return perform_wps_audit(pqr, wps)


def test_audit_postheat_mismatch_fails():
    res = _audit_pair(pqr={"postheat_applied": True}, wps={"postheat_applied": False})
    item = next(i for i in res["audit_items"] if i["parameter"] == "Postheat (Hidrojen Bake-out)")
    assert item["status"] == "FAIL"


def test_audit_postheat_absent_produces_no_item():
    res = _audit_pair()
    assert not [i for i in res["audit_items"] if i["parameter"] == "Postheat (Hidrojen Bake-out)"]


def test_audit_postheat_temp_drop_fails():
    res = _audit_pair(
        pqr={"postheat_applied": True, "postheat_temp_c": 250.0},
        wps={"postheat_applied": True, "postheat_temp_c": 200.0},
    )
    item = next(i for i in res["audit_items"] if i["parameter"] == "Postheat (Hidrojen Bake-out)")
    assert item["status"] == "FAIL"


def test_audit_postheat_match_passes():
    res = _audit_pair(
        pqr={"postheat_applied": True, "postheat_temp_c": 250.0},
        wps={"postheat_applied": True, "postheat_temp_c": 250.0},
    )
    item = next(i for i in res["audit_items"] if i["parameter"] == "Postheat (Hidrojen Bake-out)")
    assert item["status"] == "PASS"
