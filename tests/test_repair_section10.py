"""
API 1104 Section 10 (Repair of Weld Defects) — Tamir Kaynağı Testleri
- Table 11 kupon adetleri (tamir tipi x et kalınlığı)
- Table 9 Essential Variables (tamir tipi, uygulama yöntemi, paso biçimi, kazı, pah)
- Method of Application farkı: manuel/semiauto (Section 5) vs mekanize/otomatik (Section 12 / Table 20)
- ASME tamir: uyarı + QW-409 (essential FAIL yok)
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.api1104_engine import (
    get_api1104_test_specimens,
    get_api1104_qualified_thickness_range,
    get_api1104_qualified_diameter_range,
    API1104_REPAIR_TABLE,
)
from backend.engines.audit_engine import perform_wps_audit

client = TestClient(app)


def _repair(od=323.9, t=10.0, app="manual", rt="full_thickness", cat="Category I"):
    return get_api1104_test_specimens(
        od_mm=od, wall_thickness_mm=t, smys_ksi=65.0, application_method=app,
        is_category_2=(cat == "Category II"), is_repair=True, repair_type=rt,
        standard_route="section_10",
    )


def test_table11_counts_thin_and_thick():
    """Table 11: tamir tipi ve et kalınlığına göre kupon adetleri birebir."""
    checks = {
        ("full_thickness", 8.18): {"tensile": 1, "root_bend": 1, "face_bend": 1},
        ("full_thickness", 15.88): {"tensile": 1, "side_bend": 2},
        ("internal_partial", 8.18): {"tensile": 1, "face_bend": 1},
        ("internal_partial", 15.88): {"tensile": 1, "side_bend": 1},
        ("external_partial", 8.18): {"tensile": 1, "face_bend": 1},
        ("external_partial", 15.88): {"tensile": 1, "side_bend": 1},
        ("cover_pass", 8.18): {"face_bend": 1},
        ("cover_pass", 15.88): {"side_bend": 1},
        ("back_weld", 8.18): {"face_bend": 1},
        ("back_weld", 15.88): {"side_bend": 1},
    }
    for (rt, t), expected in checks.items():
        plan = _repair(t=t, rt=rt)
        got = {k: v for k, v in plan["specimens"].items() if v}
        assert got == expected, f"{rt} t={t}: {got} != {expected}"
        assert plan["is_repair"] is True
        assert plan["repair_type"] == rt
        assert len(plan["layout_coordinates"]) == sum(expected.values())


def test_method_of_application_changes_pqr_evaluation():
    """Manuel/semiauto tamirde çap Essential DEĞİL; mekanize/otomatikte Section 12/Table 20 ile Essential."""
    for app_m in ["manual", "semiautomatic"]:
        d = get_api1104_qualified_diameter_range(323.9, app_m, "section_10")
        assert d["is_essential"] is False, app_m
    for app_m in ["mechanized", "automatic"]:
        d = get_api1104_qualified_diameter_range(323.9, app_m, "section_10")
        assert d["is_essential"] is True, app_m
        assert "0.5D" in d["display_range"] or "161.9" in d["display_range"]
    # Kalınlık aralığı da farklı (Section 5 vs Section 12)
    t_manual = get_api1104_qualified_thickness_range(15.88, "Category I", "manual", "section_10")
    t_mech = get_api1104_qualified_thickness_range(15.88, "Category I", "mechanized", "section_10")
    assert t_manual["display_range"] != t_mech["display_range"]


def test_generate_passes_repair_and_invalid_type():
    r = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104", "product_form": "pipe", "manufacturing_type": "repair_weld",
        "application_method": "manual", "welding_process": "SMAW", "category": "Category I",
        "wall_thickness_mm": 10.0, "base_metal_1": "X65", "repair_type": "full_thickness",
        "selected_brand": "AS Kaynak", "position": "5G", "progression": "vertical_down",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["pqr_forecast"]["is_repair"] is True
    assert data["pqr_forecast"]["repair_type"] == "full_thickness"

    bad = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104", "product_form": "pipe", "manufacturing_type": "repair_weld",
        "application_method": "manual", "welding_process": "SMAW", "category": "Category I",
        "wall_thickness_mm": 10.0, "base_metal_1": "X65", "repair_type": "bogus", "position": "5G",
    })
    assert bad.status_code == 400


def test_specimen_plan_endpoint_repair():
    r = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104", "manufacturing_type": "repair_weld", "application_method": "manual",
        "standard_route": "section_10", "category": "Category I", "pipe_od_mm": 323.9,
        "wall_thickness_mm": 10.0, "base_metal_1": "X65", "repair_type": "cover_pass", "product_form": "pipe",
    })
    assert r.status_code == 200
    d = r.json()
    assert d["total_destructive_count"] == 1
    assert d["layout_coordinates"][0]["weld_seam"] == "repair_area"


def _audit_pair(**overrides):
    base_pqr = {
        "standard": "API 1104", "application_method": "manual", "welding_process": "SMAW",
        "manufacturing_type": "repair_weld", "standard_route": "section_10",
        "repair_type": "full_thickness", "category": "Category I", "bevel_angle": 30.0,
        "repair_beads": "multiple", "excavation_location": "centerline",
        "repair_area_length_mm": 120.0, "pipe_od_mm": 323.9, "wall_thickness_mm": 10.0,
        "base_metal_smys_ksi": 65.0, "base_metal_grade": "X65", "filler_metal_class": "E7018",
    }
    base_wps = dict(base_pqr)
    pqr = {**base_pqr, **overrides.get("pqr", {})}
    wps = {**base_wps, **overrides.get("wps", {})}
    return pqr, wps


def test_audit_repair_type_change_fails():
    pqr, wps = _audit_pair(wps={"repair_type": "cover_pass"})
    res = perform_wps_audit(pqr, wps)
    assert res["overall_status"] == "REJECTED"
    assert any("Tamir Tipi" in it["parameter"] and it["status"] == "FAIL" for it in res["audit_items"])


def test_audit_repair_bevel_over_25pct_fails():
    pqr, wps = _audit_pair(wps={"bevel_angle": 40.0})  # +33%
    res = perform_wps_audit(pqr, wps)
    assert any("Pah Açısı" in it["parameter"] and it["status"] == "FAIL" for it in res["audit_items"])


def test_audit_repair_area_length_below_50mm_fails():
    pqr, wps = _audit_pair(wps={"repair_area_length_mm": 30.0})
    res = perform_wps_audit(pqr, wps)
    assert any("Tamir Alanı Uzunluğu" in it["parameter"] and it["status"] == "FAIL" for it in res["audit_items"])


def test_audit_asme_repair_is_warning_not_fail():
    pqr = {
        "standard": "ASME Section IX", "application_method": "manual", "welding_process": "SMAW",
        "manufacturing_type": "repair_weld", "repair_type": "cover_pass",
        "base_metal_smys_ksi": 65.0, "base_metal_grade": "X65",
    }
    res = perform_wps_audit(pqr, dict(pqr))
    assert not any(it["parameter"].startswith("Tamir Tipi") and it["status"] == "FAIL" for it in res["audit_items"])
    assert any(it["parameter"] == "Tamir Kaynağı (ASME)" and it["status"] == "WARNING" for it in res["audit_items"])
