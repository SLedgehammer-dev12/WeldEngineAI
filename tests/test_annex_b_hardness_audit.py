"""Annex B Tablo B.4 hesaplı sertlik denetimi (CR-THERMO-2.7 / B.5).

Tablo B.4 modeli artık dead-code değil: denetim çıktısında gerçek
`Annex B Sertlik (Table B.4)` maddesi ve `qualified_ranges.annex_b_hardness`
üretilir; ısı göstergesi eşiği backend `max_safe_heat_input_kj_mm` değerinden beslenir.
"""

from backend.engines.audit_engine import perform_wps_audit
from backend.engines.heat_input import evaluate_annex_b_burn_through


def _base_pqr(**over):
    pqr = {
        "standard": "API 1104",
        "category": "Annex B",
        "standard_route": "annex_b",
        "manufacturing_type": "hot_tap",
        "application_method": "manual",
        "wall_thickness_mm": 12.0,
        "pipe_od_mm": 219.1,
        "base_metal_1": "X52",
        "welding_process": "SMAW",
        "filler_metal_class": "E7018-1",
        "heat_input_kj_mm": 1.0,
        "fitting_thickness_mm": 9.5,
        "preheat_c": 80.0,
        "max_interpass_c": 180.0,
    }
    pqr.update(over)
    return pqr


def _base_wps(**over):
    wps = {
        "standard": "API 1104",
        "category": "Annex B",
        "standard_route": "annex_b",
        "manufacturing_type": "hot_tap",
        "application_method": "manual",
        "wall_thickness_mm": 12.0,
        "pipe_od_mm": 219.1,
        "base_metal_1": "X52",
        "welding_process": "SMAW",
        "filler_metal_class": "E7018-1",
        "heat_input_kj_mm": 1.0,
        "fitting_thickness_mm": 9.5,
        "position": "5G",
        "progression": "vertical_down",
        "preheat_c": 80.0,
        "max_interpass_c": 180.0,
    }
    wps.update(over)
    return wps


def test_b4_item_and_range_present_in_scope():
    res = perform_wps_audit(_base_pqr(), _base_wps())
    items = {i["parameter"]: i for i in res["audit_items"]}
    assert "Annex B Sertlik (Table B.4)" in items
    assert items["Annex B Sertlik (Table B.4)"]["status"] == "PASS"
    assert "annex_b_hardness" in res["qualified_ranges"]
    assert "HV10" in res["qualified_ranges"]["annex_b_hardness"]
    # Tablo B.4 aralığı içinde: te=(2·12+9.5)/3≈11.17, CE≈0.39 → ~370-390 HV10 bandı
    assert "te=11.17 mm" in items["Annex B Sertlik (Table B.4)"]["details"]


def test_b4_clamped_when_out_of_table_scope():
    res = perform_wps_audit(_base_pqr(wall_thickness_mm=6.0), _base_wps(wall_thickness_mm=6.0))
    items = {i["parameter"]: i for i in res["audit_items"]}
    assert "Annex B Sertlik (Table B.4)" in items
    assert items["Annex B Sertlik (Table B.4)"]["status"] == "WARNING"
    assert "sınır değere" in items["Annex B Sertlik (Table B.4)"]["details"]


def test_b4_sour_warning_when_above_250hv():
    res = perform_wps_audit(_base_pqr(), _base_wps())
    params = [i["parameter"] for i in res["audit_items"]]
    assert "Annex B Sour Servis Sertlik Uyarısı" in params


def test_burn_through_reports_numeric_safe_limit():
    r = evaluate_annex_b_burn_through(3.5, 1.2)
    assert r["max_safe_heat_input_kj_mm"] == round(max(0.6, 0.4 + 0.12 * 3.5), 3)
    r2 = evaluate_annex_b_burn_through(10.0, 1.0)
    assert r2["max_safe_heat_input_kj_mm"] is None
