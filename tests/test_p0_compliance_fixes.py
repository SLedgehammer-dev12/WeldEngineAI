"""
P0 'Beyan ↔ Gerçek' Düzeltme Testleri
- ASME QW-403.9 tek paso > 13 mm -> 1.1T sınırı (FAIL değil)
- NACE MR0175/MR0103: Ni <= %1.0 ve H4/H4R (difüze hidrojen)
- Tamir (repair) PDF diyagramı dağıtıcısı
"""

from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.audit_engine import perform_wps_audit
from backend.engines.pdf_engine import _layout_kind, create_pqr_specimen_layout_drawing
from backend.database.seed_data import get_filler_safety_meta


def test_qw403_9_single_pass_caps_1_1T_not_fail():
    r = get_asme_test_specimens_and_range(coupon_thickness_t_mm=20.0, welding_process="SMAW", single_pass_over_13mm=True)
    assert r["qualified_thickness_range"]["max_base_metal_mm"] == 22.0  # 1.1 * 20
    r2 = get_asme_test_specimens_and_range(coupon_thickness_t_mm=20.0, welding_process="SMAW", single_pass_over_13mm=False)
    assert r2["qualified_thickness_range"]["max_base_metal_mm"] == 40.0  # 2T


def _asme_audit(pqr_t, wps_t, layer=15.0):
    base = {"standard": "ASME Section IX", "application_method": "manual", "welding_process": "SMAW",
            "base_metal_smys_ksi": 65, "base_metal_grade": "X65",
            "passes": [{"layer_thickness_mm": layer}]}
    pqr = dict(base, wall_thickness_mm=pqr_t)
    wps = dict(base, wall_thickness_mm=wps_t)
    return perform_wps_audit(pqr, wps)


def test_qw403_9_audit_pass_within_1_1T_and_fail_beyond():
    res_ok = _asme_audit(20.0, 20.0)
    item = next(i for i in res_ok["audit_items"] if i["parameter"].startswith("Tek Paso"))
    assert item["status"] == "PASS"
    assert res_ok["overall_status"] == "APPROVED"

    res_bad = _asme_audit(20.0, 25.0)
    item_bad = next(i for i in res_bad["audit_items"] if i["parameter"].startswith("Tek Paso"))
    assert item_bad["status"] == "FAIL"
    assert "1.1T" in item_bad["details"]


def _sour_audit(filler="E6010", model=None):
    pqr = {"standard": "API 1104", "application_method": "manual", "welding_process": "SMAW",
           "filler_metal_class": filler, "service_condition": "sour_service",
           "base_metal_smys_ksi": 65, "base_metal_grade": "X65", "wall_thickness_mm": 10}
    wps = dict(pqr)
    if model:
        wps["selected_model"] = model
    return perform_wps_audit(pqr, wps)


def test_nace_cellulosic_hydrogen_fails():
    res = _sour_audit("E6010")
    h = next(i for i in res["audit_items"] if "Difüze Hidrojen" in i["parameter"])
    assert h["status"] == "FAIL"
    assert res["overall_status"] == "REJECTED"


def test_nace_h4r_hydrogen_passes():
    res = _sour_audit("E7018-1", model="AS B-248 H4R")
    h = next(i for i in res["audit_items"] if "Difüze Hidrojen" in i["parameter"])
    assert h["status"] == "PASS"


def test_nace_austenitic_stainless_nickel_exempt():
    assert get_filler_safety_meta("ER308L")["austenitic"] is True
    res = _sour_audit("ER308L")
    ni = next(i for i in res["audit_items"] if "Nikel Sınırı" in i["parameter"])
    assert ni["status"] == "PASS"  # ostenitik: Ni yüksek ama ayrı değerlendirilir


def test_repair_pdf_diagram_dispatch():
    d = {"product_form": "pipe", "manufacturing_type_code": "repair_weld", "repair_type": "cover_pass",
         "application_method": "manual", "pqr_forecast": {"layout_coordinates": [
             {"type": "Repair Face Bend", "clock": "12:00", "color": "#6366f1"}]}}
    assert _layout_kind(d) == "repair"
    dr = create_pqr_specimen_layout_drawing(d)
    assert dr.width == 535 and dr.height == 215
    texts = [getattr(o, "text", "") for o in dr.contents if hasattr(o, "text")]
    assert any("TAMİR KAYNAĞI" in t for t in texts)
    assert any("Table 11" in t for t in texts)
