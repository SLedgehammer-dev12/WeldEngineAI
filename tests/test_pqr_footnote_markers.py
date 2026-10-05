"""
PQR tahmin kartı tablo dipnot işaretleri (footnote_refs / footnote_legend) testleri.
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.api1104_engine import get_api1104_test_specimens
from backend.engines.asme_engine import get_asme_test_specimens_and_range

client = TestClient(app)


def test_table3_small_dia_x42_no_tensile_marker():
    # 2" Gr.B (SMYS 35.5): çekme yok → T3-a işareti yok; nick'te T3-b, tümünde 2W
    f = get_api1104_test_specimens(od_mm=60.3 - 12.0, wall_thickness_mm=5.0, smys_ksi=35.5)
    assert f["specimens"]["tensile"] == 0
    assert "T3-a" not in f["footnote_refs"].get("tensile", [])
    assert "T3-b" in f["footnote_refs"].get("nick_break", [])
    assert "2W" in f["footnote_refs"].get("nick_break", [])
    assert "2W" in f["footnote_refs"].get("root_bend", [])


def test_table3_small_dia_high_smys_tensile_marker():
    # 3.5" X60: SMYS kuralı çekmeyi zorunlu kılar → tensile'da T3-a
    f = get_api1104_test_specimens(od_mm=88.9, wall_thickness_mm=5.5, smys_ksi=60.2)
    assert f["specimens"]["tensile"] == 1
    assert "T3-a" in f["footnote_refs"].get("tensile", [])
    assert f["footnote_legend"]["T3-a"]["mark"] == "a"


def test_table3_standard_8in_nick_break_reminder():
    f = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.18, smys_ksi=52.2)
    assert f["footnote_refs"].get("nick_break") == ["T3-b"]
    assert "T3-a" not in f["footnote_refs"].get("tensile", [])
    assert "2W" not in f["footnote_refs"].get("tensile", [])


def test_table3_nick_break_substitution_removes_marker():
    f = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.18, smys_ksi=52.2,
                                   rt_ut_substitution=True)
    assert f["specimens"]["nick_break"] == 0
    assert "nick_break" not in f["footnote_refs"]


def test_table_b3_saddle_markers():
    f = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.0, smys_ksi=52.2,
                                   manufacturing_type="hot_tap", hot_tap_fitting="saddle")
    assert f["is_annex_b"] is True
    assert "B3-b" in f["footnote_refs"].get("nick_break", [])
    # OD > 114.3 → B3-a yok
    assert all("B3-a" not in v for v in f["footnote_refs"].values())
    f2 = get_api1104_test_specimens(od_mm=88.9, wall_thickness_mm=6.0, smys_ksi=52.2,
                                    manufacturing_type="hot_tap", hot_tap_fitting="saddle")
    assert "B3-a" in f2["footnote_refs"].get("nick_break", [])
    assert "B3-a" in f2["footnote_refs"].get("macro_hardness", [])


def test_asme_note5_applied_and_optional():
    applied = get_asme_test_specimens_and_range(coupon_thickness_t_mm=12.0, side_bend_substitution=True)
    assert applied["footnote_refs"].get("side_bend") == ["QW451-5A"]
    optional = get_asme_test_specimens_and_range(coupon_thickness_t_mm=12.0, side_bend_substitution=False)
    assert "QW451-5B" in optional["footnote_refs"].get("root_bend", [])
    assert "QW451-5B" in optional["footnote_refs"].get("face_bend", [])


def test_asme_note3_note4_and_qw403_6():
    f = get_asme_test_specimens_and_range(coupon_thickness_t_mm=40.0, impact_testing_required=True)
    assert "QW451-3" in f["footnote_refs"].get("side_bend", [])
    assert "QW451-4" in f["footnote_refs"].get("tensile", [])
    assert "QW403-6" in f["footnote_refs"].get("charpy_impact", [])


def test_forecast_endpoint_carries_footnotes():
    res = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "consumable_strategy": "api_pipeline_cellulosic",
    })
    assert res.status_code == 200
    fc = res.json()["pqr_forecast"]
    assert fc["footnote_refs"].get("nick_break") == ["T3-b"]
    assert fc["footnote_legend"]["T3-b"]["table"] == "Table 3"
    # notes geriye uyumluluğu
    assert any("Dipnot (b)" in n for n in fc["notes"])
