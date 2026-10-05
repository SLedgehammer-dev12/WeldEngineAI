"""
API 1104 Section 10 - Repair of Weld Defects: Kapsamlı Senaryo Matrisi
(Beklenen sonuçlar ile programın sonuçlarını karşılaştırır — parametrik regresyon)

Kapsam:
- Table 11 kupon adetleri (5 tamir tipi x ince/kalın x uygulama yöntemi x kategori)
- Çap Essential Variable (manuel/semiauto: DEĞİL; mekanize/otomatik: EVET)
- Isı Girdisi Essential Variable (Cat II veya mekanize/otomatik)
- Audit kararları (Tablo 9)
- Uçtan uca (pWPS generate-passes + PQR specimen-plan)
"""

import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.api1104_engine import (
    get_api1104_test_specimens,
    get_api1104_qualified_diameter_range,
)
from backend.engines.audit_engine import perform_wps_audit

client = TestClient(app)

RTS = ["full_thickness", "internal_partial", "external_partial", "cover_pass", "back_weld"]
APPS = ["manual", "semiautomatic", "mechanized", "automatic"]
MECH = {"mechanized", "automatic"}

# Table 11 beklenen kuponlar
T11 = {
    ("full_thickness", "thin"):  {"tensile": 1, "root_bend": 1, "face_bend": 1},
    ("full_thickness", "thick"): {"tensile": 1, "side_bend": 2},
    ("internal_partial", "thin"):  {"tensile": 1, "face_bend": 1},
    ("internal_partial", "thick"): {"tensile": 1, "side_bend": 1},
    ("external_partial", "thin"):  {"tensile": 1, "face_bend": 1},
    ("external_partial", "thick"): {"tensile": 1, "side_bend": 1},
    ("cover_pass", "thin"):  {"face_bend": 1},
    ("cover_pass", "thick"): {"side_bend": 1},
    ("back_weld", "thin"):  {"face_bend": 1},
    ("back_weld", "thick"): {"side_bend": 1},
}


def _tcase(rt, t):
    return "thick" if t > 12.7 else "thin"


@pytest.mark.parametrize("rt", RTS)
@pytest.mark.parametrize("t", [8.0, 15.0])
@pytest.mark.parametrize("app", APPS)
def test_table11_and_diameter_essential(rt, t, app):
    plan = get_api1104_test_specimens(
        od_mm=323.9, wall_thickness_mm=t, smys_ksi=65.0, application_method=app,
        is_repair=True, repair_type=rt, standard_route="section_10",
    )
    got = {k: v for k, v in plan["specimens"].items() if v}
    assert got == T11[(rt, _tcase(rt, t))]
    assert all(m.get("weld_seam") == "repair_area" for m in plan["layout_coordinates"])
    assert len(plan["layout_coordinates"]) == sum(T11[(rt, _tcase(rt, t))].values())

    d = get_api1104_qualified_diameter_range(323.9, app, "section_10")
    assert d["is_essential"] == (app in MECH)


@pytest.mark.parametrize("app", APPS)
@pytest.mark.parametrize("cat2", [False, True])
def test_heat_input_essential_variable(app, cat2):
    pqr = {
        "standard": "API 1104", "application_method": app, "welding_process": "SMAW",
        "manufacturing_type": "repair_weld", "repair_type": "full_thickness",
        "category": "Category II" if cat2 else "Category I", "bevel_angle": 30.0,
        "repair_beads": "multiple", "excavation_location": "centerline",
        "repair_area_length_mm": 120.0, "pipe_od_mm": 323.9, "wall_thickness_mm": 10.0,
        "base_metal_smys_ksi": 65.0, "base_metal_grade": "X65",
        "heat_input_kj_mm": 1.0, "min_preheat_c": 20, "max_interpass_c": 180,
    }
    res = perform_wps_audit(pqr, dict(pqr))
    hi = [i for i in res["audit_items"] if "Isı Girdisi" in i["parameter"]]
    essential = any("Essential Variable" in i["parameter"] for i in hi)
    assert essential == (cat2 or app in MECH)


def _pair(**over):
    base = {
        "standard": "API 1104", "application_method": "manual", "welding_process": "SMAW",
        "manufacturing_type": "repair_weld", "standard_route": "section_10",
        "repair_type": "full_thickness", "category": "Category I", "bevel_angle": 30.0,
        "repair_beads": "multiple", "excavation_location": "centerline",
        "repair_area_length_mm": 120.0, "pipe_od_mm": 323.9, "wall_thickness_mm": 10.0,
        "base_metal_smys_ksi": 65.0, "base_metal_grade": "X65", "filler_metal_class": "E7018",
        "heat_input_kj_mm": 1.0, "min_preheat_c": 20, "max_interpass_c": 180,
    }
    return {**base, **over.get("pqr", {})}, {**base, **over.get("wps", {})}


@pytest.mark.parametrize("name,pqr_over,wps_over,expected", [
    ("identical", {}, {}, "APPROVED"),
    ("repair_type_change", {}, {"repair_type": "cover_pass"}, "REJECTED"),
    ("method_change", {}, {"application_method": "mechanized"}, "REJECTED"),
    ("bevel_plus10", {}, {"bevel_angle": 33.0}, "APPROVED"),
    ("bevel_plus30", {}, {"bevel_angle": 40.0}, "REJECTED"),
    ("length40", {}, {"repair_area_length_mm": 40.0}, "REJECTED"),
    ("length120", {}, {"repair_area_length_mm": 120.0}, "APPROVED"),
])
def test_audit_decisions(name, pqr_over, wps_over, expected):
    base_p, _ = _pair()
    p = {**base_p, **pqr_over}
    w = {**base_p, **wps_over}
    res = perform_wps_audit(p, w)
    assert res["overall_status"] == expected, name


@pytest.mark.parametrize("rt", RTS)
@pytest.mark.parametrize("t", [8.0, 15.0])
def test_endpoints_pwps_and_pqr(rt, t):
    r = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104", "product_form": "pipe", "manufacturing_type": "repair_weld",
        "application_method": "manual", "welding_process": "SMAW", "category": "Category I",
        "wall_thickness_mm": t, "base_metal_1": "X65", "repair_type": rt,
        "selected_brand": "AS Kaynak", "position": "5G",
    })
    assert r.status_code == 200
    f = r.json()["pqr_forecast"]
    assert f["is_repair"] is True
    assert f["total_destructive_count"] == sum(T11[(rt, _tcase(rt, t))].values())

    r2 = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104", "manufacturing_type": "repair_weld", "application_method": "mechanized",
        "standard_route": "section_10", "category": "Category I", "pipe_od_mm": 323.9,
        "wall_thickness_mm": t, "base_metal_1": "X65", "repair_type": rt, "product_form": "pipe",
    })
    assert r2.status_code == 200
    assert r2.json()["total_destructive_count"] == sum(T11[(rt, _tcase(rt, t))].values())
